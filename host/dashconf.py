"""Settings for the dashboards, from one TOML file kept outside the repo.

    ~/.config/arduigames/dashboards.toml   (or the path in $ARDUIGAMES_DASHBOARDS)

Each dashboard reads its own table ([projectz], [buckette]). A command-line
option beats the file, and the file beats the dashboard's built-in default.
See host/dashboards.example.toml for every setting.
"""
import os
import pathlib
import tomllib

DEFAULT_PATH = pathlib.Path.home() / ".config" / "arduigames" / "dashboards.toml"


def path():
    return pathlib.Path(os.environ.get("ARDUIGAMES_DASHBOARDS", DEFAULT_PATH))


def section(name):
    """The [name] table of the config file, or {} when there is no file."""
    p = path()
    if not p.exists():
        return {}
    with open(p, "rb") as f:
        return tomllib.load(f).get(name, {})


def pick(cli_value, conf, key, default):
    """Command line, then config file, then default."""
    if cli_value is not None:
        return cli_value
    return conf.get(key, default)
