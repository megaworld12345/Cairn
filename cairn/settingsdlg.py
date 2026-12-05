from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QSpinBox, QVBoxLayout)

from . import settings


class SettingsDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setSpacing(16)
        form = QFormLayout()
        form.setVerticalSpacing(12)
        self.theme = QComboBox()
        self.theme.addItems(["dark", "light"])
        self.theme.setCurrentText(settings.get("theme"))
        self.font = QSpinBox()
        self.font.setRange(11, 26)
        self.font.setSuffix(" px")
        self.font.setValue(settings.get("font_px"))
        self.autosave = QSpinBox()
        self.autosave.setRange(200, 5000)
        self.autosave.setSingleStep(50)
        self.autosave.setSuffix(" ms")
        self.autosave.setValue(settings.get("autosave_ms"))
        self.snap = QSpinBox()
        self.snap.setRange(30, 3600)
        self.snap.setSuffix(" s")
        self.snap.setValue(settings.get("snapshot_s"))
        self.daily = QLineEdit(settings.get("daily_folder"))
        self.tpl = QLineEdit(settings.get("template_folder"))
        self.engine = QComboBox()
        self.engine.addItems(["auto", "web", "text"])
        self.engine.setCurrentText(settings.get("engine"))
        self.trash = QCheckBox("Move deleted notes to the trash")
        self.trash.setChecked(settings.get("trash"))
        for label, w in (("Theme", self.theme), ("Editor font size", self.font), ("Autosave delay", self.autosave),
                         ("Version snapshot interval", self.snap), ("Daily notes folder", self.daily),
                         ("Templates folder", self.tpl), ("Preview engine", self.engine), ("", self.trash)):
            form.addRow(label, w)
        lay.addLayout(form)
        note = QLabel("Theme applies after restart; the preview engine applies to notes opened afterwards. "
                      "auto: full preview (math, diagrams) once a startup self-test passes · web: force it · "
                      "text: basic preview without math.")
        note.setObjectName("emptySub")
        note.setWordWrap(True)
        lay.addWidget(note)
        row = QHBoxLayout()
        row.addStretch()
        cancel, ok = QPushButton("Cancel"), QPushButton("Save")
        ok.setDefault(True)
        cancel.clicked.connect(self.reject)
        ok.clicked.connect(self._save)
        row.addWidget(cancel)
        row.addWidget(ok)
        lay.addLayout(row)

    def _save(self):
        settings.put("theme", self.theme.currentText())
        settings.put("font_px", self.font.value())
        settings.put("autosave_ms", self.autosave.value())
        settings.put("snapshot_s", self.snap.value())
        settings.put("daily_folder", self.daily.text().strip() or "Journal")
        settings.put("template_folder", self.tpl.text().strip() or "Templates")
        if self.engine.currentText() != settings.get("engine"):
            settings.put("web_ok", "")  # run the self-test again on next start
            settings.put("web_pending", False)
        settings.put("engine", self.engine.currentText())
        settings.put("trash", self.trash.isChecked())
        self.accept()
