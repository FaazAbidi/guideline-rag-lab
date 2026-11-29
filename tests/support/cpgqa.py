import json
from pathlib import Path


def write_cpgqa_de(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    main = [
        {
            "question_id": "q1",
            "guideline_title": "Brustschmerz",
            "question_stem": "Was ist die häufigste Ursache von Brustschmerz in der Hausarztpraxis?",
            "correct_answer": "Brustwandsyndrom",
            "distractor_1": "Akutes Koronarsyndrom",
            "distractor_2": "Lungenembolie",
            "distractor_3": "Stabile KHK",
            "distractor_4": "Die Frage ist fehlerhaft",
            "distractor_5": "Weiß ich nicht.",
            "context_excerpt": "Brustwandsyndrom 43-47 %",
            "guideline_page": "21",
            "comment": "",
            "context_type": "table",
            "question_type": "knowledge",
            "guideline_url": "https://register.awmf.org/de/leitlinien/detail/053-023",
            "modified_after_validation": False,
            "difficulty_resident": "medium",
        },
        {
            "question_id": "q2",
            "guideline_title": "Exokrines Pankreaskarzinom",
            "question_stem": "Wie lange dauert die adjuvante Chemotherapie bei 75 kg Körpergewicht?",
            "correct_answer": "Die Frage ist fehlerhaft",
            "distractor_1": "3 Monate",
            "distractor_2": "6 Monate",
            "distractor_3": "12 Monate",
            "distractor_4": "24 Monate",
            "distractor_5": "Weiß ich nicht.",
            "context_excerpt": "",
            "guideline_page": "88-89",
            "context_type": "full_text",
            "question_type": "hallucination",
            "guideline_url": "https://register.awmf.org/de/leitlinien/detail/032-010OL",
        },
    ]
    variants = {
        "4opt": [
            {
                "Question_ID": "q1",
                "question": main[0]["question_stem"],
                "A": "Akutes Koronarsyndrom",
                "B": "Brustwandsyndrom",
                "C": "Lungenembolie",
                "D": "Stabile KHK",
                "answer": "B",
            },
            {
                "Question_ID": "q2",
                "question": main[1]["question_stem"],
                "A": "3 Monate",
                "B": "6 Monate",
                "C": "12 Monate",
                "D": "24 Monate",
                "answer": "B",
            },
        ],
        "5opt": [
            {
                "Question_ID": "q1",
                "question": main[0]["question_stem"],
                "A": "Akutes Koronarsyndrom",
                "B": "Brustwandsyndrom",
                "C": "Lungenembolie",
                "D": "Stabile KHK",
                "E": "Die Frage ist fehlerhaft",
                "answer": "B",
            },
            {
                "Question_ID": "q2",
                "question": main[1]["question_stem"],
                "A": "3 Monate",
                "B": "6 Monate",
                "C": "12 Monate",
                "D": "24 Monate",
                "E": "Die Frage ist fehlerhaft",
                "answer": "E",
            },
        ],
        "6opt": [
            {
                "Question_ID": "q1",
                "question": main[0]["question_stem"],
                "A": "Akutes Koronarsyndrom",
                "B": "Brustwandsyndrom",
                "C": "Weiß ich nicht.",
                "D": "Stabile KHK",
                "E": "Die Frage ist fehlerhaft",
                "F": "Lungenembolie",
                "answer": "B",
            },
            {
                "Question_ID": "q2",
                "question": main[1]["question_stem"],
                "A": "3 Monate",
                "B": "6 Monate",
                "C": "12 Monate",
                "D": "24 Monate",
                "E": "Die Frage ist fehlerhaft",
                "F": "Weiß ich nicht.",
                "answer": "E",
            },
        ],
    }
    (directory / "cpgQA_DE_main.json").write_text(json.dumps(main, ensure_ascii=False))
    for suffix, rows in variants.items():
        (directory / f"cpgQA_DE_{suffix}.json").write_text(json.dumps(rows, ensure_ascii=False))
    return directory


GUIDELINE_MAP = {
    "Brustschmerz": "awmf-053-023@2.2",
    "Exokrines Pankreaskarzinom": "awmf-032-010ol@3.1",
}
