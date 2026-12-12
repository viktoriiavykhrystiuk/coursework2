"""Кольорові теми застосунку (темна / світла) та таблиця стилів Qt (QSS)."""

DARK = {
    "bg": "#1b1c1f", "panel": "#25272b", "panel2": "#2e3035", "border": "#3a3d43",
    "text": "#e7e8ea", "muted": "#9a9ea6", "accent": "#5b8def", "accent_hover": "#76a0f2",
    "accent_text": "#ffffff", "good": "#4fb36a", "bad": "#e5534b", "view_bg": "#121315",
}

LIGHT = {
    "bg": "#eef0f3", "panel": "#ffffff", "panel2": "#f6f7f9", "border": "#d5d9df",
    "text": "#1f2328", "muted": "#626a74", "accent": "#2f6fe0", "accent_hover": "#4a84ea",
    "accent_text": "#ffffff", "good": "#2e9a4d", "bad": "#cf3b33", "view_bg": "#dde1e7",
}

THEMES = {"dark": DARK, "light": LIGHT}


def stylesheet(t):
    return f"""
    QWidget {{ color: {t['text']}; font-size: 10pt; }}
    QMainWindow, QWidget#central, QScrollArea, QWidget#sidebarInner {{ background: {t['bg']}; }}
    QToolTip {{ background: {t['panel2']}; color: {t['text']}; border: 1px solid {t['border']}; }}

    /* --- бічна панель і картки --- */
    QFrame#section, QFrame#card, QFrame#slot {{
        background: {t['panel']}; border: 1px solid {t['border']}; border-radius: 8px;
    }}
    QLabel#sectionTitle {{ font-weight: 600; font-size: 10.5pt; }}
    QLabel#appTitle {{ font-size: 13pt; font-weight: 700; }}
    QLabel#hint, QLabel#cardTitle, QLabel#cardSub, QLabel#muted {{ color: {t['muted']}; }}
    QLabel#hint {{ font-size: 9pt; }}
    QLabel#cardTitle {{ font-size: 9pt; }}
    QLabel#cardValue {{ font-size: 16pt; font-weight: 700; }}
    QLabel#cardSub {{ font-size: 8.5pt; }}
    QLabel#thumb {{ background: {t['view_bg']}; border: 1px solid {t['border']}; border-radius: 6px; color: {t['muted']}; }}
    QLabel#placeholder {{ color: {t['muted']}; background: transparent; font-size: 11pt; }}

    /* --- кнопки --- */
    QPushButton {{
        background: {t['panel2']}; border: 1px solid {t['border']}; border-radius: 6px;
        padding: 6px 12px;
    }}
    QPushButton:hover {{ border-color: {t['accent']}; }}
    QPushButton:disabled {{ color: {t['muted']}; background: {t['panel']}; }}
    QPushButton#primary {{
        background: {t['accent']}; color: {t['accent_text']}; border: none; font-weight: 600;
        padding: 9px 12px;
    }}
    QPushButton#primary:hover {{ background: {t['accent_hover']}; }}
    QPushButton#primary:disabled {{ background: {t['border']}; color: {t['muted']}; }}
    QPushButton#small {{ padding: 3px 8px; }}

    /* --- поля вводу --- */
    QComboBox, QSpinBox, QDoubleSpinBox {{
        background: {t['panel2']}; border: 1px solid {t['border']}; border-radius: 6px;
        padding: 4px 6px; min-height: 20px;
    }}
    QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{ border-color: {t['accent']}; }}
    QComboBox QAbstractItemView {{
        background: {t['panel']}; border: 1px solid {t['border']};
        selection-background-color: {t['accent']}; selection-color: {t['accent_text']};
    }}
    QSlider::groove:horizontal {{ height: 4px; background: {t['border']}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {t['accent']}; border-radius: 2px; }}
    QSlider::handle:horizontal {{
        background: {t['accent']}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
    }}
    QCheckBox::indicator {{ width: 15px; height: 15px; }}

    /* --- вкладки --- */
    QTabWidget::pane {{ border: 1px solid {t['border']}; border-radius: 8px; background: {t['panel']}; top: -1px; }}
    QTabBar::tab {{
        background: transparent; color: {t['muted']}; padding: 8px 16px;
        border-bottom: 2px solid transparent;
    }}
    QTabBar::tab:selected {{ color: {t['text']}; border-bottom: 2px solid {t['accent']}; }}
    QTabBar::tab:hover {{ color: {t['text']}; }}

    /* --- перегляд зображень --- */
    QGraphicsView#imageView {{ background: {t['view_bg']}; border: none; border-radius: 6px; }}
    QSplitter::handle {{ background: {t['border']}; }}

    /* --- таблиця --- */
    QTableWidget {{
        background: {t['panel']}; alternate-background-color: {t['panel2']};
        border: 1px solid {t['border']}; border-radius: 6px; gridline-color: {t['border']};
        selection-background-color: {t['accent']}; selection-color: {t['accent_text']};
    }}
    QHeaderView::section {{
        background: {t['panel2']}; color: {t['muted']}; border: none;
        border-bottom: 1px solid {t['border']}; padding: 6px; font-weight: 600;
    }}

    /* --- панель інструментів і рядок стану --- */
    QToolBar {{ background: {t['panel']}; border: none; border-bottom: 1px solid {t['border']}; spacing: 4px; padding: 4px; }}
    QToolBar::separator {{ background: {t['border']}; width: 1px; margin: 6px 8px; }}
    QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 4px 8px; }}
    QToolButton:hover {{ background: {t['panel2']}; border-color: {t['border']}; }}
    QToolButton:disabled {{ color: {t['muted']}; }}
    QStatusBar {{ background: {t['panel']}; border-top: 1px solid {t['border']}; color: {t['muted']}; }}
    QProgressBar {{
        background: {t['panel2']}; border: 1px solid {t['border']}; border-radius: 5px;
        text-align: center; max-height: 14px;
    }}
    QProgressBar::chunk {{ background: {t['accent']}; border-radius: 4px; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; }}
    QScrollBar::handle:vertical {{ background: {t['border']}; border-radius: 4px; min-height: 30px; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; }}
    QScrollBar::handle:horizontal {{ background: {t['border']}; border-radius: 4px; min-width: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    """
