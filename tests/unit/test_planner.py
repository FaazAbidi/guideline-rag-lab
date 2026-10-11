from pathlib import Path

import pytest

from grl.datasets.evidence import EvidenceMapper
from grl.datasets.store import DatasetStore
from grl.errors import InvalidInputError, NotFoundError
from grl.experiments.config import load_experiment
from grl.experiments.planner import Filters, Planner
from grl.indexes import IndexStore
from grl.models.registry import ModelRegistry
from tests.support.experiments import experiment_workspace, experiment_yaml


@pytest.fixture
def setup(tmp_path: Path):
    workspace, index_id = experiment_workspace(tmp_path)
    path = tmp_path / "e.yaml"
    path.write_text(experiment_yaml(index_id))
    return workspace, load_experiment(path)


def test_plan_expands_models_conditions_and_items_model_by_model(setup):
    workspace, config = setup
    plan = Planner(workspace).plan(config)
    assert len(plan.trials) == 2 * 3 * 4
    assert [t.model.name for t in plan.trials[:12]] == ["edge-a"] * 12
    assert {t.condition_name for t in plan.trials} == {"closed_book", "bm25_k2", "oracle"}


def test_trial_keys_are_unique_and_stable(setup):
    workspace, config = setup
    first = [t.key for t in Planner(workspace).plan(config).trials]
    assert len(set(first)) == len(first)
    assert first == [t.key for t in Planner(workspace).plan(config).trials]


def test_keys_change_when_condition_changes(setup, tmp_path: Path):
    workspace, config = setup
    changed = config.model_copy(
        update={
            "conditions": {"bm25_k2": config.conditions["bm25_k2"].model_copy(update={"top_k": 3})}
        }
    )
    original = {t.key for t in Planner(workspace).plan(config).trials}
    assert not {t.key for t in Planner(workspace).plan(changed).trials} & original


def test_condition_name_does_not_change_keys(setup):
    workspace, config = setup
    renamed = config.model_copy(update={"conditions": {"rag": config.conditions["bm25_k2"]}})
    original = {
        t.key for t in Planner(workspace).plan(config).trials if t.condition_name == "bm25_k2"
    }
    assert {t.key for t in Planner(workspace).plan(renamed).trials} == original


def test_filters_limit_models_conditions_items_and_count(setup):
    workspace, config = setup
    plan = Planner(workspace).plan(
        config,
        Filters(models=["edge-b"], conditions=["closed_book"], items=["q1", "q2", "q3"], limit=2),
    )
    assert [(t.model.name, t.condition_name, t.item.id) for t in plan.trials] == [
        ("edge-b", "closed_book", "q1"),
        ("edge-b", "closed_book", "q2"),
    ]


def test_split_selects_items(setup):
    workspace, config = setup
    plan = Planner(workspace).plan(config.model_copy(update={"split": "dev"}))
    assert len({t.item.id for t in plan.trials}) == 2


def test_oracle_trials_carry_chunks_overlapping_gold_evidence(setup):
    workspace, config = setup
    plan = Planner(workspace).plan(config, Filters(conditions=["oracle"]))
    assert len(plan.trials) == 8
    chunks = {c.id: c for c in IndexStore(workspace).chunks(plan.index_ids["bm25"])}
    for trial in plan.trials:
        texts = " ".join(chunks[i].text for i in trial.oracle_chunk_ids)
        assert "Chemotherapie" in texts
        assert {chunks[i].guideline_key for i in trial.oracle_chunk_ids} == {"pankreas@1"}


def test_oracle_skips_items_without_mapped_evidence(setup, tmp_path: Path):
    workspace, config = setup
    datasets = DatasetStore(workspace)
    items = datasets.items("qa")
    items[0] = items[0].model_copy(update={"gold_evidence": []})
    datasets.save("qa", items, source_format="jsonl", trainable=False, sources={}, replace=True)
    EvidenceMapper(workspace).map("qa", "test")
    plan = Planner(workspace).plan(config, Filters(conditions=["oracle", "closed_book"]))
    assert plan.skipped == {"oracle": ["q0"]}
    assert sum(t.condition_name == "closed_book" for t in plan.trials) == 8


def test_oracle_requires_mapped_evidence(tmp_path: Path):
    workspace, index_id = experiment_workspace(tmp_path, map_evidence=False)
    path = tmp_path / "e2.yaml"
    path.write_text(experiment_yaml(index_id))
    with pytest.raises(NotFoundError, match="map-evidence"):
        Planner(workspace).plan(load_experiment(path), Filters(conditions=["oracle"]))


def test_unknown_format_or_filter_is_rejected(setup):
    workspace, config = setup
    bad = config.model_copy(
        update={
            "conditions": {
                "x": config.conditions["closed_book"].model_copy(update={"format": "mcq9"})
            }
        }
    )
    with pytest.raises(InvalidInputError, match="mcq9"):
        Planner(workspace).plan(bad)
    with pytest.raises(InvalidInputError, match="nope"):
        Planner(workspace).plan(config, Filters(conditions=["nope"]))


def test_cloud_models_need_permission(setup, tmp_path: Path):
    workspace, config = setup
    cloud = tmp_path / "cloud.yaml"
    cloud.write_text(
        "judge:\n  base_url: https://api.example.com/v1\n  model: j\n  locality: cloud\n"
    )
    ModelRegistry(workspace).add(cloud)
    with pytest.raises(InvalidInputError, match="cloud"):
        Planner(workspace).plan(
            config.model_copy(update={"models": ["judge"], "allow_cloud": True})
        )
