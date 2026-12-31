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

    property var activeUnsavedToast: null
    property bool wasDirty: false

    // 统一 Toast 提示入口：
    // - "success" -> 绿色 (Severity.Success，成功)
    // - "notice"  -> 黄色 (Severity.Warning，注意)
    // - "warning" -> 红色 (Severity.Error，警告)
    function showToast(level, title, text, timeoutMs) {
        let sev = Severity.Warning
        if (level === "success")
            sev = Severity.Success
        else if (level === "warning")
            sev = Severity.Error
        else
            sev = Severity.Warning

        floatLayer.createInfoBar({
            title: title || "",
            text: text || "",
            severity: sev,
            timeout: (timeoutMs === undefined) ? 2200 : timeoutMs,
            position: Position.BottomRight,
            closable: true
        })
    }

    function closeUnsavedToast() {
        if (activeUnsavedToast) {
            activeUnsavedToast.close()
            activeUnsavedToast = null
        }
    }

    function saveSettings() {
        closeUnsavedToast()
        if (ctrl.commitSave()) {
            showToast(
                "success",
                ctrl.strings["settings.saved"] || "Saved",
                ctrl.strings["settings.general.note"] || "",
                1800
            )
        } else {
            showToast(
                "warning",
                ctrl.strings["settings.saveFailed"] || "Save failed",
                "",
                2800
            )
        }
    }

    function discardDraft(silent) {
        closeUnsavedToast()
        ctrl.revertToSaved()
        refreshRows()
        if (!silent) {
            showToast(
                "notice",
                ctrl.strings["settings.discarded"] || "Unsaved changes discarded",
                "",
                2000
            )
        }
    }

    function requestClose() {
        if (ctrl.dirty) {
            if (!activeUnsavedToast) {
                floatLayer.createCustom(unsavedCloseToast)
            }
        } else {
            closeUnsavedToast()
            win.visible = false
        }
    }

    function discardAndClose() {
        discardDraft(true)
        win.visible = false
    }

    function saveAndClose() {
        closeUnsavedToast()
        if (ctrl.commitSave()) {
            win.visible = false
        } else {
            showToast(
                "warning",
                ctrl.strings["settings.saveFailed"] || "Save failed",
                "",
                2800
            )
        }
    }

    Connections {
        target: ctrl
        function onCardsChanged() { win.refreshRows() }
        function onDirtyChanged() {
            const nowDirty = Boolean(ctrl.dirty)
            if (win.visible && nowDirty && !win.wasDirty) {
                win.showToast(
                    "notice",
                    ctrl.strings["settings.unsaved"] || "Unsaved draft",
                    ctrl.strings["settings.general.note"] || "",
                    2400
                )
            } else if (!nowDirty) {
                win.closeUnsavedToast()
            }
            win.wasDirty = nowDirty
        }
        function onFoldChanged(cardId, folded) {
            for (let i = 0; i < drawerModel.count; ++i) {
                if (drawerModel.get(i).cardId === cardId) {
                    drawerModel.setProperty(i, "folded", folded)
                    break
                }
            }
        }
    }

    Component.onCompleted: {
        wasDirty = Boolean(ctrl.dirty)
        refreshRows()
    }

    onInitialCardIdChanged: {
        if (initialCardId !== "") {
            openDrawerDetail(initialCardId)
        }
    }

    onVisibleChanged: {
        if (visible) {
            closeUnsavedToast()
            wasDirty = Boolean(ctrl.dirty)
            refreshRows()
            if (initialCardId !== "") {
                openDrawerDetail(initialCardId)
            }
        } else {
            closeUnsavedToast()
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

    // 存在未保存修改时关闭窗口的红色警告 Toast（带快捷操作按钮，不阻断操作）
    Component {
        id: unsavedCloseToast

        InfoBar {
            id: unsavedBar
            Layout.fillWidth: true
            isDynamic: true
            severity: Severity.Error
            position: Position.BottomRight
            timeout: -1
            closable: true
            title: ctrl.strings["settings.unsaved.title"] || ""
            text: ctrl.strings["settings.unsaved.desc"] || ""

            Component.onCompleted: win.activeUnsavedToast = unsavedBar
            Component.onDestruction: {
                if (win.activeUnsavedToast === unsavedBar)
                    win.activeUnsavedToast = null
            }

            customContent: [
                Button {
                    highlighted: true
                    text: ctrl.strings["settings.unsaved.saveClose"] || "Save & Close"
                    onClicked: win.saveAndClose()
                },
                Button {
                    text: ctrl.strings["settings.unsaved.discard"] || "Discard"
                    onClicked: win.discardAndClose()
                }
            ]
        }
    }
}
