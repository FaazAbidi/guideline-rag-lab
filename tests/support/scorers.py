from grl.retrieval.analysis import GermanAnalyzer


class OverlapScorer:
    def __init__(self):
        self._analyzer = GermanAnalyzer()
        self.calls = 0

    def score(self, query: str, passages: list[str]) -> list[float]:
        self.calls += 1
        terms = set(self._analyzer.analyze(query))
        return [len(terms & set(self._analyzer.analyze(p))) / max(len(terms), 1) for p in passages]
