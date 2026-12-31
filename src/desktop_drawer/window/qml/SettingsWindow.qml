import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI

// 标准 Windows 11 设置窗口（RinUI FluentWindow）：保留原生最小化/最大化/关闭按钮、常规左侧导航栏与主从页面栈
FluentWindow {
    id: win
    objectName: "settingsWindow"

    width: 960
    height: 760
    minimumWidth: 640
    minimumHeight: 480
    visible: false
    title: ctrl.strings["settings.title"] || "DeskDrawer"

    // 显式保留标准 Windows 窗口三键（最小化、最大化/还原、关闭）
    minimizeVisible: true
    maximizeVisible: true
    closeVisible: true
    minimizeEnabled: true
    closeEnabled: true

    // 标准 Windows 11 设置布局：左 Mica 导航栏默认展开（宽度 < 720px 时自动收起），右侧为圆角内容画布
    appLayerEnabled: true
    navigationView.navExpandWidth: 260
    navigationView.navMinimumExpandWidth: 720

    property string initialCardId: ""
    property string selectedCardId: ""
    readonly property url drawersPageUrl: Qt.resolvedUrl("settings_pages/DrawersPage.qml")
    readonly property url drawerDetailPageUrl: Qt.resolvedUrl("settings_pages/DrawerDetailPage.qml")
    readonly property url generalPageUrl: Qt.resolvedUrl("settings_pages/GeneralPage.qml")
    property alias drawerModel: drawerModel

    // 仅追踪抽屉 ID 顺序，避免调整滑块/开关触发 cardsChanged 时重建左侧导航并意外折叠子菜单
    readonly property string cardOrderKey: {
        const cards = ctrl.cards || []
        const ids = []
        for (let i = 0; i < cards.length; ++i)
            ids.push(cards[i].id)
        return ids.join(",")
    }

    defaultPage: generalPageUrl

    navigationItems: {
        const ids = cardOrderKey ? cardOrderKey.split(",") : []
        const drawerSubItems = []
        for (let i = 0; i < ids.length; ++i) {
            const cid = ids[i]
            drawerSubItems.push({
                title: ctrl.strings["module." + cid] || cid,
                page: drawerPageUrl(cid),
                icon: moduleIconName(cid)
            })
        }
        return [
            {
                title: ctrl.strings["settings.tab.general"] || "General",
                page: generalPageUrl,
                icon: "ic_fluent_settings_20_regular"
            },
            {
                title: ctrl.strings["settings.tab.drawers"] || "Drawers",
                page: drawersPageUrl,
                icon: "ic_fluent_panel_right_20_regular",
                subItems: drawerSubItems
            }
        ]
    }

    function drawerPageUrl(cardId) {
        switch (cardId) {
        case "clock": return Qt.resolvedUrl("settings_pages/DrawerClockPage.qml")
        case "dday": return Qt.resolvedUrl("settings_pages/DrawerDdayPage.qml")
        case "weather": return Qt.resolvedUrl("settings_pages/DrawerWeatherPage.qml")
        case "schedule": return Qt.resolvedUrl("settings_pages/DrawerSchedulePage.qml")
        case "banner": return Qt.resolvedUrl("settings_pages/DrawerBannerPage.qml")
        case "news": return Qt.resolvedUrl("settings_pages/DrawerNewsPage.qml")
        case "launcher": return Qt.resolvedUrl("settings_pages/DrawerLauncherPage.qml")
        default: return drawerDetailPageUrl
        }
    }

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

    function openDrawerDetail(cardId) {
        if (!cardId)
            return
        selectedCardId = cardId
        navigationView.push(drawerPageUrl(cardId))
    }

    function refreshRows() {
        drawerModel.clear()
        const cards = ctrl.cards || []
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

    function findCardData(cardId) {
        const cards = ctrl.cards || []
        for (let i = 0; i < cards.length; ++i) {
            if (cards[i].id === cardId)
                return cards[i]
        }
        return null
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

    Connections {
        target: ctrl
        function onCardsChanged() { win.refreshRows() }
        function onFoldChanged(cardId, folded) {
            for (let i = 0; i < drawerModel.count; ++i) {
                if (drawerModel.get(i).cardId === cardId) {
                    drawerModel.setProperty(i, "folded", folded)
                    break
                }
            }
        }
    }

    Component.onCompleted: refreshRows()

    onInitialCardIdChanged: {
        if (initialCardId !== "") {
            openDrawerDetail(initialCardId)
        }
    }

    onVisibleChanged: {
        if (visible) {
            confirmDialog.close()
            refreshRows()
            if (initialCardId !== "") {
                openDrawerDetail(initialCardId)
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
