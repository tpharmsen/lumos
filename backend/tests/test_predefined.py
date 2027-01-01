import json
from pathlib import Path

from alembic import command
from sqlalchemy import create_engine, text

from lumos.gradient import GradientSpec, frame
from lumos.light import lamp_channels
from lumos.migrate import config_for, migrate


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


def test_stored_colours_keep_their_look(tmp_path: Path) -> None:
    path = tmp_path / "lumos.db"
    command.upgrade(config_for(path), "0003")
    engine = create_engine(f"sqlite:///{path}")
    insert = text("INSERT INTO presets (name, lights) VALUES ('p', :lights)")
    with engine.begin() as connection:
        connection.execute(insert, {"lights": '{"a": {"color": "#ff3800"}, "b": {"temp": 2700}}'})
    migrate(path)
    with engine.connect() as connection:
        lights = json.loads(connection.execute(text("SELECT lights FROM presets")).scalar_one())
    assert lights == {"a": {"color": "#ff8000"}, "b": {"temp": 2700}}
    engine.dispose()


def test_looping_predefined_gradients_start_at_random(tmp_path: Path) -> None:
    path = tmp_path / "lumos.db"
    migrate(path)
    engine = create_engine(f"sqlite:///{path}")
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT spec FROM gradients"))
        specs = [GradientSpec.model_validate_json(row[0]) for row in rows]
    assert all(spec.random_start == (spec.loop != "none") for spec in specs)
    engine.dispose()


def test_coral_reef_never_turns_whitish(tmp_path: Path) -> None:
    path = tmp_path / "lumos.db"
    migrate(path)
    engine = create_engine(f"sqlite:///{path}")
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT spec FROM gradients"))
        specs = [GradientSpec.model_validate_json(row[0]) for row in rows]
    reef = next(spec for spec in specs if spec.name == "Coral reef")
    for second in range(reef.period):
        # A saturated colour has at least one LED channel far below the strongest.
        levels = lamp_channels(frame(reef, second).color or "")
        assert min(levels) < 0.4 * max(levels), second
    assert {frame(reef, s).color for s in range(360, 481)} == {"#ffb030"}
    engine.dispose()
