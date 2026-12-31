import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI

// 使用 RinUI 0.5.0 原生 FluentWindow + NavigationView + Dialog + FloatLayer 构建 Windows 11 风格总控窗口
FluentWindow {
    id: win
    objectName: "settingsWindow"

    width: 880
    height: 860
    minimumWidth: 640
    minimumHeight: 480
    visible: false
    title: ctrl.strings["settings.title"] || "DeskDrawer"

    navigationView.navExpandWidth: 232
    navigationView.navMinimumExpandWidth: 720

    property string initialCardId: ""
    property string expandedId: "clock"
    readonly property url drawersPageUrl: Qt.resolvedUrl("settings_pages/DrawersPage.qml")
    readonly property url generalPageUrl: Qt.resolvedUrl("settings_pages/GeneralPage.qml")
    property alias drawerModel: drawerModel

    defaultPage: drawersPageUrl

    navigationItems: [
        {
            title: ctrl.strings["settings.tab.drawers"] || "Drawers",
            page: drawersPageUrl,
            icon: "ic_fluent_panel_right_20_regular"
        },
        {
            title: ctrl.strings["settings.tab.general"] || "General",
            page: generalPageUrl,
            icon: "ic_fluent_settings_20_regular",
            position: Position.Bottom
        }
    ]

    function moduleIconName(id) {
        switch (id) {
        case "clock": return "ic_fluent_clock_20_regular"
        case "dday": return "ic_fluent_timer_20_regular"
        case "weather": return "ic_fluent_weather_sunny_20_regular"
        case "schedule": return "ic_fluent_calendar_clock_20_regular"
        case "banner": return "ic_fluent_text_quote_20_regular"
        case "news": return "ic_fluent_news_20_regular"
        case "launcher": return "ic_fluent_apps_20_regular"
        default: return "ic_fluent_grid_20_regular"
        }
    }

    function refreshRows() {
        drawerModel.clear()
        const cards = ctrl.cards
        for (let i = 0; i < cards.length; ++i) {
            const card = cards[i]
            drawerModel.append({
                "cardId": card.id,
                "autoCollapse": card.autoCollapse,
                "collapseDelay": card.collapseDelay,
                "allowSwipe": card.allowSwipe,
                "swipeThreshold": card.swipeThreshold,
                "touchDeadzone": card.touchDeadzone,
                "folded": card.folded,
                "hidden": card.hidden
            })
        }
    }

    function saveSettings() {
        if (ctrl.commitSave()) {
            floatLayer.createInfoBar({
                title: ctrl.strings["settings.saved"] || "Saved",
                text: ctrl.strings["settings.general.note"] || "",
                severity: Severity.Success,
                timeout: 1800,
                position: Position.Bottom
            })
        } else {
            floatLayer.createInfoBar({
                title: ctrl.strings["settings.saveFailed"] || "Save failed",
                severity: Severity.Error,
                timeout: 2400,
                position: Position.Bottom
            })
        }
    }

    function discardDraft() {
        ctrl.revertToSaved()
        refreshRows()
    }

    function requestClose() {
        if (ctrl.dirty) {
            confirmDialog.open()
        } else {
            win.visible = false
        }
    }

    function discardAndClose() {
        discardDraft()
        confirmDialog.close()
        win.visible = false
    }

    function saveAndClose() {
        if (ctrl.commitSave()) {
            confirmDialog.close()
            win.visible = false
        } else {
            confirmDialog.close()
            floatLayer.createInfoBar({
                title: ctrl.strings["settings.saveFailed"] || "Save failed",
                severity: Severity.Error,
                timeout: 2400,
                position: Position.Bottom
            })
        }
    }

    Component.onCompleted: refreshRows()

    onInitialCardIdChanged: {
        if (initialCardId !== "") {
            expandedId = initialCardId
            navigationView.safePush(drawersPageUrl, false, false)
        }
    }

    onVisibleChanged: {
        if (visible) {
            confirmDialog.close()
            refreshRows()
            expandedId = initialCardId !== "" ? initialCardId : "clock"
            if (initialCardId !== "") {
                navigationView.safePush(drawersPageUrl, false, false)
            }
        }
    }

    onClosing: (close) => {
        close.accepted = false
        requestClose()
    }

    Shortcut {
        sequence: "Ctrl+S"
        onActivated: win.saveSettings()
    }

    ListModel {
        id: drawerModel
    }

    // RinUI 原生 Windows 11 ContentDialog 风格未保存确认弹窗
    Dialog {
        id: confirmDialog
        title: ctrl.strings["settings.unsaved.title"] || ""
        modal: true

        Text {
            Layout.fillWidth: true
            typography: Typography.Body
            wrapMode: Text.Wrap
            color: Theme.currentTheme.colors.textSecondaryColor
            text: ctrl.strings["settings.unsaved.desc"] || ""
        }

        footer: DialogButtonBox {
            Button {
                text: ctrl.strings["settings.unsaved.saveClose"] || "Save & Close"
                highlighted: true
                onClicked: win.saveAndClose()
            }
            Button {
                text: ctrl.strings["settings.unsaved.discard"] || "Discard"
                onClicked: win.discardAndClose()
            }
            Button {
                text: ctrl.strings["settings.unsaved.cancel"] || "Cancel"
                flat: true
                onClicked: confirmDialog.close()
            }
        }
    }
}
