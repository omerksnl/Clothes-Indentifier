"""Normal persistent browser transport; verification requires the user's action."""
import logging
import time
from types import SimpleNamespace
from urllib.parse import urlparse

from .base_scraper import PROJECT_ROOT

logger = logging.getLogger(__name__)


class HMVerificationRequired(RuntimeError):
    pass


class HMBrowser:
    def __init__(self):
        from playwright.sync_api import sync_playwright

        self.engine = sync_playwright().start()
        try:
            self.context = self.engine.chromium.launch_persistent_context(
                str(PROJECT_ROOT / '.cache' / 'hm-browser'),
                channel='chrome', headless=False, locale='tr-TR',
            )
        except Exception:
            self.engine.stop()
            raise
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()

    def fetch(self, url):
        if urlparse(url).hostname != 'www2.hm.com':
            response = self.context.request.get(url, timeout=30000)
            if not response.ok:
                raise RuntimeError(f'H&M image HTTP {response.status}')
            return SimpleNamespace(content=response.body(), status_code=response.status)

        path = urlparse(url).path
        link = self.page.locator(f'a[href="{path}"]')
        if '/productpage.' in path and link.count():
            # Follow the visible product link through the site's own navigation.
            link.first.click(timeout=15000)
            self.page.wait_for_url('**' + path, wait_until='domcontentloaded', timeout=60000)
            response = None
        else:
            response = self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
        if response and response.status == 429:
            raise HMVerificationRequired(f'H&M HTTP {response.status}; collection paused.')
        deadline = time.monotonic() + 180
        notified = False
        while True:
            html = self.page.content()
            if 'access denied' in self.page.title().lower() or "You don't have permission to access" in html:
                raise HMVerificationRequired('H&M Access Denied: the server refused access. Collection stopped; no automatic retry. Saved products will resume on a later run.')
            blocked = 'sec-if-cpt-container' in html
            if not blocked and urlparse(self.page.url).path == path and self.page.locator('script#__NEXT_DATA__').count():
                break
            if not notified:
                logger.warning('H&M verification/page loading: complete any verification in the open Chrome window. Waiting up to 3 minutes.')
                notified = True
            if time.monotonic() > deadline:
                raise HMVerificationRequired('H&M page is still unavailable. Complete verification in Chrome and rerun; its local session is preserved.')
            self.page.wait_for_timeout(1000)

        if '/productpage.' in url:
            article = url.split('/productpage.', 1)[1].split('.', 1)[0]
            grid = self.page.locator(f'li[data-testid^="grid-image-{article}_"]')
            try:
                grid.first.wait_for(state='attached', timeout=20000)
            except Exception as exc:
                raise RuntimeError(f'H&M {article}: rendered product grid unavailable') from exc
            # Load inline lazy images, without opening the zoom viewer.
            for item in grid.all():
                item.scroll_into_view_if_needed(timeout=10000)
                self.page.wait_for_timeout(150)
            self.page.wait_for_function(
                '(prefix) => [...document.querySelectorAll("li[data-testid]")].filter(e => e.dataset.testid.startsWith(prefix)).every(e => { const i=e.querySelector("img"); return !i || i.complete; })',
                arg=f'grid-image-{article}_', timeout=20000,
            )
        html = self.page.content()
        return SimpleNamespace(text=html, content=html.encode('utf-8'), status_code=200)

    def close(self):
        try:
            self.context.close()
        finally:
            self.engine.stop()
