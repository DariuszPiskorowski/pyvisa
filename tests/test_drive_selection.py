import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication
import main_gui


class DriveSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.settings_path = os.path.join(self.tmp.name, 'settings.ini')
        self.settings_patch = patch.object(
            main_gui, 'QSettings',
            side_effect=lambda *args: QSettings(self.settings_path, QSettings.Format.IniFormat),
        )
        self.timer_patch = patch.object(main_gui.QTimer, 'singleShot')
        self.settings_patch.start()
        self.timer_patch.start()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.settings_patch.stop)
        self.addCleanup(self.timer_patch.stop)

    def test_choice_is_saved_and_restored(self):
        first = main_gui.MainWindow()
        combo = first.terminal_panel.drive_combo
        self.assertEqual(combo.count(), 24)
        self.assertEqual(combo.currentText(), 'D:')
        combo.setCurrentText('E:')
        first.settings.sync()
        second = main_gui.MainWindow()
        self.assertEqual(second.terminal_panel.drive_combo.currentText(), 'E:')
        first.close()
        second.close()

    def test_selected_drive_used_for_capture(self):
        window = main_gui.MainWindow()
        window.terminal_panel.drive_combo.setCurrentText('E:')
        device = MagicMock(instrument_type='oscilloscope')
        with patch.object(window.device_panel, 'get_enabled_devices', return_value=[device]), \
             patch.object(main_gui.os, 'makedirs') as mkdir, \
             patch.object(main_gui, 'CaptureThread') as worker:
            worker.return_value.isRunning.return_value = False
            window.capture_screenshots()
            mkdir.assert_called_once_with('E:\\Oscilloscope', exist_ok=True)
            self.assertEqual(worker.call_args.args[1], 'E:\\Oscilloscope')
            worker.return_value.start.assert_called_once()
        window.capture_thread = None
        window.close()

    def test_unavailable_drive_is_reported_without_starting_capture(self):
        window = main_gui.MainWindow()
        window.terminal_panel.drive_combo.setCurrentText('E:')
        device = MagicMock(instrument_type='oscilloscope')
        with patch.object(window.device_panel, 'get_enabled_devices', return_value=[device]), \
             patch.object(main_gui.os, 'makedirs', side_effect=OSError('drive unavailable')), \
             patch.object(main_gui, 'CaptureThread') as worker:
            window.capture_screenshots()
            worker.assert_not_called()
            self.assertIn('Cannot access E:\\Oscilloscope', window.terminal_panel.terminal.toPlainText())
        window.close()


if __name__ == '__main__':
    unittest.main()
