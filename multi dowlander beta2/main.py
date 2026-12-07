import sys
import ctypes
from PyQt5.QtWidgets import QApplication
from gui import AnaPencere

if __name__ == "__main__":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("multidownloader.app.1")
    except Exception:
        pass
    app = QApplication(sys.argv)
    pencere = AnaPencere()
    pencere.show()
    sys.exit(app.exec_())
