"""Session-scoped browser permission fixtures and narrowly scoped cookie consent.

Native Chromium permission prompts are not page DOM controls. Use Playwright's
origin-specific grants instead of OS clicks or globally accepting all prompts.
"""
import asyncio
import re
import urllib.parse
from browser_lifecycle import target_closed
from model import safe_url
from policy import origin

# Deliberately synthetic: never obtain the workstation's real location or media.
TEST_LOCATION = {'latitude': 0, 'longitude': 0, 'accuracy': 100}
MEDIA_ARGS = ['--use-fake-device-for-media-stream']
PERMISSIONS = ['geolocation', 'microphone', 'camera']
CONSENT_CONTAINERS = ('#onetrust-banner-sdk,#CybotCookiebotDialog,#cookie-law-info-bar,'
    '#cookie-notice,#cookiescript_injected,.cky-consent-container,.cmplz-cookiebanner,'
    '[role=dialog],dialog[open],[role=alertdialog],[role=banner],'
    '[id*="cookie" i][id*="banner" i],[class*="cookie" i][class*="banner" i],'
    '[id*="cookie" i][id*="consent" i],[class*="cookie" i][class*="consent" i],'
    '[id*="cookie" i][id*="notice" i],[class*="cookie" i][class*="notice" i]')
COOKIE_CUE = re.compile(r'\b(?:we (?:use|utilize) cookies|(?:this (?:site|website)|our (?:site|website)) uses cookies|cookie (?:consent|policy|preferences|settings|notice)|(?:use|accept|allow|manage|necessary|essential|required|optional|all) cookies|cookies (?:for|to|on|are|help|and))\b', re.I)
# No generic "OK", "Continue", or "Yes": these can be business operations.
CHOICES = [
    re.compile(r'^(?:allow|accept) (?:this time|once|for this session|for now|temporarily)$', re.I),
    re.compile(r'^(?:accept|allow|use) (?:only )?(?:necessary|essential|required)(?: cookies)?(?: only)?$', re.I),
    re.compile(r'^(?:reject all(?: cookies)?|decline optional cookies|reject non-essential cookies|only necessary cookies|necessary cookies only|essential cookies only)$', re.I),
    re.compile(r'^(?:accept all(?: cookies)?|allow all(?: cookies)?|accept cookies|allow cookies|accept|i accept|agree to cookies)$', re.I),
]
ACTION = re.compile('|'.join('(?:'+p.pattern+')' for p in CHOICES), re.I)


def same_target(url, root):
    try:
        return urllib.parse.urlsplit(url).scheme in ('http','https') and origin(url) == origin(root)
    except (ValueError, TypeError):
        return False


def origin_url(url):
    p = urllib.parse.urlsplit(url)
    return p.scheme + '://' + p.netloc


async def configure_permissions(audit):
    """Called for every new isolated context, including browser restarts."""
    try:
        await asyncio.wait_for(audit.context.set_geolocation(dict(TEST_LOCATION)), timeout=5)
        await asyncio.wait_for(audit.context.grant_permissions(PERMISSIONS, origin=origin_url(audit.root)), timeout=5)
    except Exception as error:
        # Unsupported browser builds are visible in the report; don't grant globally.
        audit.run.add('Browser / Permissions', safe_url(audit.root), 'Temporary test permissions',
                      'Target-origin permission fixtures are available',
                      'Could not apply temporary grants ('+type(error).__name__+'). Native permission behavior remains unverified.', 'Blocked')
        return
    audit.run.progress('Browser permissions','Temporary target-origin location, microphone and camera permissions enabled for this isolated session; synthetic location and media are used.',None)


class CookieConsent:
    def __init__(self, audit):
        self.audit = audit
        self.attempts = {}
        self.locks = {}
        self.reported = set()

    def containers(self, frame):
        return frame.locator(CONSENT_CONTAINERS).filter(has_text=COOKIE_CUE)

    async def install(self, page):
        # A late banner can intercept a click/fill between normal readiness probes.
        # Locator handlers run only at Playwright actionability boundaries, not as a
        # background clicker. Restrict them to actual consent-like containers.
        if not hasattr(page, 'add_locator_handler'):
            return
        candidate = self.containers(page).filter(has=page.get_by_role('button',name=ACTION)).first
        async def handle():
            await self.recover(page)
        await asyncio.wait_for(page.add_locator_handler(candidate, handle, no_wait_after=True), timeout=5)

    async def recover(self, page):
        if self.audit.run.cancel.is_set() or not same_target(page.url,self.audit.root):
            return False
        lock = self.locks.setdefault(page, asyncio.Lock())
        # Never deadlock if an actionability handler runs while consent is being clicked.
        if lock.locked():return False
        async with lock:
            try:return await asyncio.wait_for(self._recover(page), timeout=4)
            except Exception as error:
                if target_closed(error) or page.is_closed():raise
                return False

    async def _recover(self,page):
        # Same-origin frames only: never grant/accept on external embeds or redirects.
        for frame in page.frames[:12]:
            if not same_target(frame.url,self.audit.root):continue
            containers=self.containers(frame)
            for i in range(min(await containers.count(),12)):
                banner=containers.nth(i)
                if not await banner.is_visible():continue
                # Avoid form-based transactions/authentication masquerading as consent.
                if await banner.locator('input[type=password],input[autocomplete=one-time-code],input[type=tel],input[type=email]').count():continue
                for choice in CHOICES:
                    buttons=banner.get_by_role('button',name=choice)
                    visible=[]
                    for j in range(min(await buttons.count(),8)):
                        button=buttons.nth(j)
                        if await button.is_visible() and await button.is_enabled():visible.append(button)
                    if len(visible)!=1:continue
                    button=visible[0]
                    key=(page,frame.url,choice.pattern)
                    if self.attempts.get(key,0)>=2:continue
                    self.attempts[key]=self.attempts.get(key,0)+1
                    try:
                        # Avoid recursive locator handlers: click through a bounded
                        # element handle, retaining Playwright actionability checks.
                        handle=await button.element_handle(timeout=800)
                        if handle is None:continue
                        try:await handle.click(timeout=1300)
                        finally:await handle.dispose()
                        # Do not label an unverified disappearance a pass.
                        try:await banner.wait_for(state='hidden',timeout=700);closed=True
                        except Exception:closed=not await button.is_visible()
                        msg='Cookie consent action clicked; '+('banner/control disappeared.' if closed else 'banner remains visible; further recovery is bounded.')
                        log_key=(safe_url(page.url),choice.pattern,closed)
                        if log_key not in self.reported:
                            self.reported.add(log_key)
                            self.audit.run.progress('Authentication' if self.audit.auth else 'Browser permissions',msg,None)
                            self.audit.run.add('Browser / Permissions',safe_url(page.url),'Cookie consent recovery','Recognized cookie consent does not obstruct testing',msg,'Passed' if closed else 'Needs Review')
                        return closed
                    except Exception as error:
                        if target_closed(error) or page.is_closed():raise
                        return False
        return False
