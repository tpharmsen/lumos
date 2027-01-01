from pathlib import Path

from sqlalchemy import create_engine, text

from lumos.gradient import GradientSpec
from lumos.migrate import migrate


def test_predefined_gradients_are_valid_and_added_only_once(tmp_path: Path) -> None:
    path = tmp_path / "lumos.db"
    migrate(path)
    engine = create_engine(f"sqlite:///{path}")
    query = text("SELECT spec FROM gradients ORDER BY id")
    with engine.connect() as connection:
        specs = [GradientSpec.model_validate_json(row[0]) for row in connection.execute(query)]
    assert [s.name for s in specs] == [
        "Coral", "Northern lights", "Forest", "Sunrise", "Sunset to bedtime", "Coral reef",
    ]  # fmt: skip
    assert [s.duration for s in specs[3:5]] == [1800, 1800]

    with engine.begin() as connection:
        connection.execute(text("DELETE FROM gradients"))
    migrate(path)
    with engine.connect() as connection:
        assert connection.execute(query).all() == []
    engine.dispose()
