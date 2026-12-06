from __future__ import annotations

import queue
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from git_repo_sync.app import GitRepoSyncApp
from git_repo_sync.git_service import GitOperationResult


class ShutdownTests(unittest.TestCase):
    def make_app(self, shutdown_after: bool = True) -> Mock:
        # Exercise the controller without opening a window or powering off the host.
        app = Mock(spec=GitRepoSyncApp)
        app.events = queue.Queue()
        app._busy = False
        app._shutdown_after_sync = shutdown_after
        app.status_text = Mock()
        app.settings = Mock()
        app.repo_list = Mock()
        app.repo_list.curselection.return_value = (0,)
        app.repositories = [Path("/tmp/repo")]
        return app

    def finish(self, app: Mock, *statuses: str) -> None:
        results = [
            GitOperationResult(Path(f"/tmp/repo-{index}"), "sync", status, "detail")
            for index, status in enumerate(statuses)
        ]
        app.events.put(("done", (results, Path("/tmp/sync.log"))))
        GitRepoSyncApp._process_events(app)

    def test_shutdown_waits_for_batch_completion(self) -> None:
        app = self.make_app()
        app.events.put(("result", GitOperationResult(Path("/tmp/repo"), "sync", "pushed", "ok")))
        GitRepoSyncApp._process_events(app)
        app._shutdown_pc.assert_not_called()
        self.finish(app, "pushed", "pulled", "synced", "unchanged")
        app._shutdown_pc.assert_called_once_with()
        self.assertFalse(app._shutdown_after_sync)

    def test_normal_sync_failures_and_empty_batches_do_not_shutdown(self) -> None:
        for shutdown_after, statuses in (
            (False, ("pushed",)),
            (True, ("pushed", "failed")),
            (True, ()),
        ):
            with self.subTest(shutdown_after=shutdown_after, statuses=statuses):
                app = self.make_app(shutdown_after)
                self.finish(app, *statuses)
                app._shutdown_pc.assert_not_called()
                self.assertFalse(app._shutdown_after_sync)

    @patch("git_repo_sync.app.messagebox.showerror")
    def test_fatal_error_clears_pending_shutdown(self, showerror: Mock) -> None:
        app = self.make_app()
        app.events.put(("fatal", RuntimeError("sync failed")))
        GitRepoSyncApp._process_events(app)
        self.assertFalse(app._shutdown_after_sync)
        app._shutdown_pc.assert_not_called()
        showerror.assert_called_once()

    @patch("git_repo_sync.app.threading.Thread")
    def test_run_sets_shutdown_only_for_requested_batch(self, thread: Mock) -> None:
        for shutdown_after in (True, False):
            app = self.make_app()
            GitRepoSyncApp._run(app, shutdown_after=shutdown_after)
            self.assertEqual(app._shutdown_after_sync, shutdown_after)
            app._set_busy.assert_called_once_with(True)
        self.assertEqual(thread.return_value.start.call_count, 2)

    @patch("git_repo_sync.app.messagebox.showinfo")
    @patch("git_repo_sync.app.threading.Thread")
    def test_empty_selection_and_busy_app_do_not_start_sync(self, thread: Mock, showinfo: Mock) -> None:
        app = self.make_app(False)
        app.repo_list.curselection.return_value = ()
        GitRepoSyncApp._run(app, shutdown_after=True)
        self.assertFalse(app._shutdown_after_sync)
        app._busy = True
        GitRepoSyncApp._run(app, shutdown_after=True)
        thread.assert_not_called()

    @patch("git_repo_sync.app.subprocess.run")
    def test_shutdown_saves_settings_and_uses_native_command(self, run: Mock) -> None:
        for platform, command in (
            ("linux", ["systemctl", "poweroff"]),
            ("win32", ["shutdown", "/s", "/t", "0"]),
            ("darwin", ["shutdown", "-h", "now"]),
        ):
            with self.subTest(platform=platform), patch("git_repo_sync.app.sys.platform", platform):
                app = self.make_app()
                GitRepoSyncApp._shutdown_pc(app)
                app.settings.save.assert_called_once_with()
                run.assert_called_with(command, check=True, capture_output=True, text=True, timeout=10)

    @patch("git_repo_sync.app.messagebox.showerror")
    @patch("git_repo_sync.app.subprocess.run")
    def test_shutdown_errors_are_reported(self, run: Mock, showerror: Mock) -> None:
        for error in (
            FileNotFoundError("systemctl missing"),
            subprocess.CalledProcessError(1, ["systemctl", "poweroff"], stderr="Access denied"),
            subprocess.TimeoutExpired(["systemctl", "poweroff"], 10),
        ):
            with self.subTest(error=error):
                run.side_effect = error
                app = self.make_app()
                GitRepoSyncApp._shutdown_pc(app)
                app.status_text.set.assert_called_with("Sync succeeded, but shutdown failed.")
        self.assertEqual(showerror.call_count, 3)


if __name__ == "__main__":
    unittest.main()
