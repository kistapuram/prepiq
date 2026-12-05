from . import (aptitude, assistant, auth, coding, dashboard, demo, interview, jobmatch, main, officer, profile,
               progress, readiness, resume, studio, tracker)

BLUEPRINTS = [
    main.bp, auth.bp, dashboard.bp, profile.bp, aptitude.bp, coding.bp,
    resume.bp, jobmatch.bp, interview.bp, readiness.bp, assistant.bp,
    demo.bp, progress.bp, tracker.bp, studio.bp, officer.bp,
]


def register_blueprints(app):
    for blueprint in BLUEPRINTS:
        app.register_blueprint(blueprint)
