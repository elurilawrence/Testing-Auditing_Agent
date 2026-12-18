"""Per-assessment monotonic measurements. Never collect input values or URLs."""
import time
from contextlib import contextmanager


class Performance:
    def __init__(self):
        self.stages = {}
        self.pages = []
        self.count = 0
        self.rss = self.cpu = None

    def sample(self, rss, cpu):
        self.count += 1
        self.rss = max(self.rss or 0, rss)
        self.cpu = max(self.cpu or 0, cpu)

    @contextmanager
    def measure(self, name):
        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed = (time.perf_counter() - start) * 1000
            self.stages[name] = round(self.stages.get(name, 0) + elapsed, 2)

    def page(self, task, start):
        self.pages.append(dict(page_id=task.key, status=task.state,
                               elapsed_ms=round((time.perf_counter()-start)*1000, 2)))

    def summary(self, run, elapsed):
        cov = run.coverage
        pages = sorted(self.pages, key=lambda row: -row['elapsed_ms'])
        return dict(schema=1, run_id=run.id, state=run.state,
                    elapsed_ms=round(elapsed*1000, 2), stages_ms=self.stages,
                    pages=self.pages, slowest_pages=pages[:5],
                    slowest_stages=sorted(self.stages, key=self.stages.get, reverse=True)[:5],
                    parallel_work=run.discovery.get('parallel_work',{}) if hasattr(run,'discovery') else {},
                    resource_samples=self.count,
                    peak_tree_rss_mb=self.rss,
                    peak_engine_cpu_pct=self.cpu,
                    navigation={k: cov.get(k, 0) for k in
                                ('pages_found','pages_checked','pages_blocked','pages_failed',
                                 'pages_pending','duplicates','navigation_actions')})

