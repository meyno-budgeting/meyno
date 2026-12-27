import nox

nox.options.default_venv_backend = "uv"


# Note: Python 3.15 is allowed by requires-python, but not tested until
# PySide6 supports it beyond "initial support" (expected in 6.13).
@nox.session(python=["3.14"])
def tests(session: nox.Session) -> None:
    session.run("uv", "sync", "--active", "--frozen", "--quiet", external=True)
    session.run("pytest")
