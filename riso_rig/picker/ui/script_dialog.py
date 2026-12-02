# -*- coding: utf-8 -*-
"""스크립트 버튼 만들기·편집 창: 이름 · 언어(Python/MEL) · 코드."""
from __future__ import absolute_import

from ..compat.qt import QtCore, QtGui, QtWidgets, exec_
from ..i18n import tr

LANGS = (("python", "Python"), ("mel", "MEL"))


class ScriptDialog(QtWidgets.QDialog):
    def __init__(self, parent=None, label="", lang="python", code=""):
        super(ScriptDialog, self).__init__(parent)
        self.setWindowTitle(tr("script_title"))
        self.resize(460, 340)
        layout = QtWidgets.QVBoxLayout(self)

        form = QtWidgets.QFormLayout()
        self.edit_label = QtWidgets.QLineEdit(label)
        self.cmb_lang = QtWidgets.QComboBox()
        for key, name in LANGS:
            self.cmb_lang.addItem(name, key)
        self.cmb_lang.setCurrentIndex(max(0, self.cmb_lang.findData(lang)))
        form.addRow(tr("script_name"), self.edit_label)
        form.addRow(tr("script_lang"), self.cmb_lang)
        layout.addLayout(form)

        self.edit_code = QtWidgets.QPlainTextEdit()
        font = QtGui.QFont("Consolas")
        font.setStyleHint(QtGui.QFont.Monospace)
        self.edit_code.setFont(font)
        self.edit_code.setPlainText(code)
        layout.addWidget(self.edit_code, 1)

        self.lbl_hint = QtWidgets.QLabel()
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setStyleSheet("color:#9A9A9A;")
        layout.addWidget(self.lbl_hint)
        self.cmb_lang.currentIndexChanged.connect(self._update_hint)
        self._update_hint()

        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _update_hint(self, *_):
        self.lbl_hint.setText(tr("script_hint_mel") if self.lang() == "mel" else tr("script_hint_python"))

    def lang(self):
        return self.cmb_lang.currentData() or "python"

    def values(self):
        return self.edit_label.text().strip(), self.lang(), self.edit_code.toPlainText()


def edit_script(parent, label="", lang="python", code=""):
    """창을 띄워 (이름, 언어, 코드)를 돌려줍니다. 취소하면 None."""
    dialog = ScriptDialog(parent, label, lang, code)
    if exec_(dialog) != QtWidgets.QDialog.Accepted:
        return None
    return dialog.values()
