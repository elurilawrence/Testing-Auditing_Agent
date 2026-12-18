"""Microsoft Dev Tunnels entry compatibility; not an authentication bypass."""
from urllib.parse import urlsplit, urljoin
from policy import origin

WARNING_HEADER = 'X-Tunnel-Skip-AntiPhishing-Page'


def is_dev_tunnel(url):
    try:
        p = urlsplit(url)
        host = (p.hostname or '').lower()
        return p.scheme == 'https' and host.endswith('.devtunnels.ms') and bool(host[:-len('.devtunnels.ms')]) and not (p.username or p.password)
    except ValueError:
        return False


def navigation_headers(root, url, method, resource_type, headers):
    """Only a permitted HTML navigation to the selected tunnel gets the non-secret header."""
    if not is_dev_tunnel(root) or method.upper() != 'GET' or resource_type != 'document':
        return None
    try:
        if origin(root) != origin(url) or not is_dev_tunnel(url):
            return None
    except ValueError:
        return None
    return {**{k: v for k, v in headers.items() if k.lower() != WARNING_HEADER.lower()}, WARNING_HEADER: 'true'}


def entry_status_message(status):
    if status in (401, 403):
        return f'Tunnel entry returned HTTP {status}. Check tunnel access and application permissions. Normal Chrome sign-in is not shared with the isolated testing browser.'
    if status in (502, 503, 504):
        return f'Tunnel entry returned HTTP {status}. The tunnel relay or hosted application may be unavailable; verify the forwarded port and running service before attributing a defect.'
    return ''


def external_redirect(root, url, location):
    try:
        return bool(location and is_dev_tunnel(root) and origin(root) == origin(url) and origin(urljoin(url, location)) != origin(root))
    except ValueError:
        return False


def entry_warning(title, text):
    # Require Microsoft tunnel context AND warning-page language; not a generic Login button.
    value = (title + '\n' + text[:4000]).lower()
    return ('dev tunnel' in value or 'devtunnels.ms' in value) and any(s in value for s in ('anti-phishing', 'only continue if', 'you are about to visit', 'you are about to access', 'trust the person', 'trust the owner'))
