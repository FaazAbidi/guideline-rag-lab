from grl.retrieval.analysis import GermanAnalyzer


def test_lowercases_drops_stopwords_and_stems():
    assert GermanAnalyzer().analyze("Die Schmerzen der Patienten") == ["schmerz", "patient"]


def test_keeps_numbers_and_codes():
    assert GermanAnalyzer().analyze("Typ 1 und C5DC") == ["typ", "1", "c5dc"]


def test_stemming_and_stopwords_can_be_disabled():
    analyzer = GermanAnalyzer(stemming=False, stopwords=False)
    assert analyzer.analyze("Die Schmerzen") == ["die", "schmerzen"]
