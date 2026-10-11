from pathlib import Path

from grl.corpus.models import Element, ElementKind, ExtractedDocument, ExtractorInfo


class FakeExtractor:
    def __init__(self, version: str = "1"):
        self.version = version
        self.calls: list[Path] = []

    @property
    def info(self) -> ExtractorInfo:
        return ExtractorInfo(name="fake", version=self.version, options={})

    def extract(self, path: Path) -> ExtractedDocument:
        self.calls.append(path)
        pages = path.read_text().split("\f")
        elements = [
            Element(kind=ElementKind.TEXT, text=line, page=number)
            for number, page in enumerate(pages, start=1)
            for line in page.splitlines()
            if line.strip()
        ]
        return ExtractedDocument(extractor=self.info, page_count=len(pages), elements=elements)


def write_source(path: Path, *pages: str) -> Path:
    path.write_text("\f".join(pages))
    return path
