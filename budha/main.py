from budha.application import Application


def main(app_id: str, version: str, profile: str, argv: list[str]) -> int:
    app = Application(app_id=app_id, version=version, profile=profile)
    return app.run(argv)
