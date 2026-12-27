"""Runs the same network inside a visitor's browser, with Pyodide.

Nothing in the network changes. Only two things differ from web.py: there are no
threads in a browser, and buttons arrive through a small shared mailbox.
"""
import json

import trustroom.agents


class OneByOne:
    """Same as a thread pool, but one call after the other."""

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False

    def map(self, work, items):
        return [work(item) for item in items]

    def submit(self, work, *args):
        result = work(*args)
        return type("Done", (), {"result": lambda self: result})()


trustroom.agents.ThreadPoolExecutor = OneByOne

from trustroom import log, web  # noqa: E402  (after the change above)

page = None  # set by worker.js: page.show(state), page.wait(ms), page.take(), page.reply(number, error)


class BrowserApp(web.App):
    job = None

    def start(self, job, *args) -> None:
        if self.busy:
            raise ValueError("Wait for the current job to finish.")
        self.reset()
        self.run += 1
        self.busy = True
        self.job = (job, *args)  # started by listen(), after the button got its answer

    def _ask_principal(self, seen: dict):
        def judge(dispute: dict) -> str:
            key = (dispute["note"], dispute["first"], dispute["second"])
            if key not in seen:
                self.dispute, self._choice = dispute, ""
                while not self._choice:
                    pause(1)
                seen[key], self.dispute = self._choice, None
            return seen[key]

        return judge


def press_buttons() -> None:
    """Do what the visitor asked for since the last look."""
    while message := page.take():
        request = json.loads(message)
        try:
            web.handle(request["path"], request["body"])
            page.reply(request["number"], "")
        except (web.Rejected, ValueError, KeyError, TypeError) as error:
            page.reply(request["number"], str(error))


def show() -> None:
    page.show(json.dumps(web.APP.state()))


def pause(seconds: float) -> None:
    """Wait, but keep the page up to date and the buttons working."""
    if seconds <= 0:
        return
    show()
    page.wait(int(seconds * 1000))  # ends early when a button is pressed
    press_buttons()
    show()


class Clock:
    sleep = staticmethod(pause)


def listen() -> None:
    """Called when a button is pressed and nothing is running."""
    press_buttons()
    while web.APP.job:
        job, web.APP.job = web.APP.job, None
        show()
        web.APP._run(*job)
        press_buttons()
    show()


def begin(connection) -> None:
    global page
    page = connection
    log.time = Clock
    web.APP = BrowserApp()
    show()
