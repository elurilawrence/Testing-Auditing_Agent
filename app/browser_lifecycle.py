"""Recognize browser lifecycle failures without confusing them with application defects."""
class BrowserInterrupted(RuntimeError):
    pass

def target_closed(error):
    return type(error).__name__ == 'TargetClosedError' or (type(error).__name__ == 'Error' and ('Target page, context or browser has been closed' in str(error) or 'Page crashed' in str(error)))

def page_lost(page, crashed=()):
    return page is None or any(page is candidate for candidate in crashed) or bool(getattr(page, "is_closed", lambda: False)())
