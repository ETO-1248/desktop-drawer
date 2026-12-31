import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI

// 参考 Fluent Launcher 风格：RinUI 原生 FluentWindow + 紧凑折叠侧栏（展开为亚克力浮层）+ 顶栏居中搜索 + 主从导航栈
FluentWindow {
    id: win
    objectName: "settingsWindow"

    width: 960
    height: 760
    minimumWidth: 680
    minimumHeight: 500
    visible: false
    title: ctrl.strings["settings.title"] || "DeskDrawer"

    // 取消内层画布框，让整窗直接透出统一 Mica / Acrylic 背景；侧栏默认收起为 40px 图标轨，点击 ≡ 展开为亚克力浮层。
    appLayerEnabled: false
    navigationView.navExpandWidth: 256
    navigationView.navMinimumExpandWidth: 9999

    property string initialCardId: ""
    property string selectedCardId: ""
    readonly property url drawersPageUrl: Qt.resolvedUrl("settings_pages/DrawersPage.qml")
    readonly property url drawerDetailPageUrl: Qt.resolvedUrl("settings_pages/DrawerDetailPage.qml")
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

    // 标题栏居中搜索建议数据源（覆盖全部抽屉模块 + 全局设置）
    readonly property var searchEntries: {
        const list = []
        const cards = ctrl.cards || []
        for (let i = 0; i < cards.length; ++i) {
            const c = cards[i]
            const name = ctrl.strings["module." + c.id] || c.title || c.id
            list.push({ "title": name + " (" + c.id + ")", "kind": "drawer", "id": c.id })
        }
        list.push({
            "title": ctrl.strings["settings.tab.general"] || "General",
            "kind": "general",
            "id": "general"
        })
        return list
    }

    titleBarArea: AutoSuggestBox {
        id: searchBox
        width: Math.min(360, Math.max(200, parent.width - 140))
        anchors.centerIn: parent
        placeholderText: ctrl.strings["settings.search.placeholder"] || "Search..."
        model: win.searchEntries
        textRole: "title"

        onSuggestionChosen: (suggestion) => win.openBySearch(suggestion)
        onAccepted: win.openBySearch(searchBox.text)
    }

    function openBySearch(query) {
        const q = (query || "").trim().toLowerCase()
        if (!q)
            return
        for (let i = 0; i < searchEntries.length; ++i) {
            const item = searchEntries[i]
            if (item.title.toLowerCase().includes(q) || item.id.toLowerCase() === q) {
                searchBox.userInput = false
                searchBox.text = ""
                searchBox.userInput = true
                if (item.kind === "general") {
                    navigationView.safePush(generalPageUrl, false, false)
                } else {
                    openDrawerDetail(item.id)
                }
                return
            }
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
        navigationView.push(drawerDetailPageUrl)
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
