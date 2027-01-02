import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as QQC
import QtQuick.Layouts
import RinUI

// 标准 Windows 11 设置窗口（RinUI FluentWindow）：DR 应用图标 + 最多 3 条 Toast 队列 + 抽屉/时间与校时/底部通用导航
FluentWindow {
    id: win
    objectName: "settingsWindow"

    width: 960
    height: 760
    minimumWidth: 640
    minimumHeight: 480
    visible: false
    title: ctrl.strings["settings.title"] || "DeskDrawer"
    icon: ctrl.appIconUrl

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
    readonly property url pluginsPageUrl: Qt.resolvedUrl("settings_pages/PluginsPage.qml")
    readonly property url drawerDetailPageUrl: Qt.resolvedUrl("settings_pages/DrawerDetailPage.qml")
    readonly property url timeSyncPageUrl: Qt.resolvedUrl("settings_pages/TimeSyncPage.qml")
    readonly property url appearancePageUrl: Qt.resolvedUrl("settings_pages/AppearancePage.qml")
    readonly property url generalPageUrl: Qt.resolvedUrl("settings_pages/GeneralPage.qml")
    readonly property url aboutPageUrl: Qt.resolvedUrl("settings_pages/AboutPage.qml")
    property alias drawerModel: drawerModel

    // 追踪官方抽屉 ID 顺序，避免调节滑块/开关时重建导航并折叠子菜单
    readonly property string officialOrderKey: {
        const cards = ctrl.cards || []
        const ids = []
        for (let i = 0; i < cards.length; ++i) {
            if (cards[i].source !== "third_party")
                ids.push(cards[i].id)
        }
        return ids.join(",")
    }

    defaultPage: drawersPageUrl

    navigationItems: {
        const officialIds = officialOrderKey ? officialOrderKey.split(",") : []
        const drawerSubItems = []
        for (let i = 0; i < officialIds.length; ++i) {
            const cid = officialIds[i]
            drawerSubItems.push({
                title: cardTitle(cid),
                page: drawerPageUrl(cid),
                icon: moduleIconName(cid)
            })
        }

        return [
            {
                title: ctrl.strings["settings.tab.drawers"] || "Drawers",
                page: drawersPageUrl,
                icon: "ic_fluent_panel_right_20_regular",
                subItems: drawerSubItems
            },
            {
                title: ctrl.strings["settings.tab.plugins"] || "Plugins",
                page: pluginsPageUrl,
                icon: "ic_fluent_puzzle_piece_20_regular"
            },
            {
                title: ctrl.strings["settings.tab.time"] || "Time & Sync",
                page: timeSyncPageUrl,
                icon: "ic_fluent_clock_alarm_20_regular"
            },
            {
                title: ctrl.strings["settings.tab.appearance"] || "Appearance",
                page: appearancePageUrl,
                icon: "ic_fluent_color_20_regular"
            },
            {
                title: ctrl.strings["settings.tab.general"] || "General",
                page: generalPageUrl,
                icon: "ic_fluent_settings_20_regular",
                position: Position.Bottom
            },
            {
                title: ctrl.strings["settings.tab.about"] || "About",
                page: aboutPageUrl,
                icon: "ic_fluent_info_20_regular",
                position: Position.Bottom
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
        default: return "ic_fluent_plug_connected_20_regular"
        }
    }

    function openDrawerDetail(cardId) {
        if (!cardId)
            return
        selectedCardId = cardId
        const targetUrl = drawerPageUrl(cardId)
        if (String(navigationView.currentPage || "") !== String(targetUrl)) {
            if (navigationView.pushInProgress)
                navigationView.pushInProgress = false
            navigationView.push(targetUrl)
        }
    }

    function refreshRows() {
        const allCards = ctrl.cards || []
        const cards = []
        for (let k = 0; k < allCards.length; ++k) {
            if (allCards[k].source !== "third_party")
                cards.push(allCards[k])
        }
        let sameOrder = (drawerModel.count === cards.length)
        if (sameOrder) {
            for (let i = 0; i < cards.length; ++i) {
                if (drawerModel.get(i).cardId !== cards[i].id) {
                    sameOrder = false
                    break
                }
            }
        }
        if (sameOrder) {
            const fields = [
                "autoCollapse", "collapseDelay", "allowSwipe",
                "swipeThreshold", "touchDeadzone", "folded", "hidden"
            ]
            for (let i = 0; i < cards.length; ++i) {
                const row = drawerModel.get(i)
                const card = cards[i]
                for (let j = 0; j < fields.length; ++j) {
                    const key = fields[j]
                    if (row[key] !== card[key])
                        drawerModel.setProperty(i, key, card[key])
                }
            }
            return
        }
        drawerModel.clear()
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

    function cardTitle(cardId) {
        if (!cardId)
            return ""
        const localized = ctrl.strings["module." + cardId]
        if (localized)
            return localized
        const card = findCardData(cardId)
        return (card && card.title) ? card.title : cardId
    }

    property string lastVisitedPage: ""
    property bool suppressPageToast: false
    // 温和防打扰策略：单次未保存周期内，离开页面最多只轻提示 1 次，避免每次切页重复弹窗
    property bool dirtyToastShown: false

    // 统一 Toast 提示入口（同屏最多保留 3 条，超出时关闭最旧一条）：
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

        // 限制同时最多存在 3 个 Toast：即将达到上限时先淘汰最旧的条目
        if (floatLayer && typeof floatLayer.determinePosition === "function") {
            const container = floatLayer.determinePosition(Position.BottomRight)
            if (container && container.children) {
                const liveBars = []
                for (let i = 0; i < container.children.length; ++i) {
                    const child = container.children[i]
                    if (child && child.visible && typeof child.close === "function") {
                        liveBars.push(child)
                    }
                }
                while (liveBars.length >= 3) {
                    const oldest = liveBars.shift()
                    try {
                        oldest.close()
                    } catch (e) {
                        oldest.visible = false
                    }
                }
            }
        }

        floatLayer.createInfoBar({
            title: title || "",
            text: text || "",
            severity: sev,
            timeout: (timeoutMs === undefined) ? 2200 : timeoutMs,
            position: Position.BottomRight,
            closable: true
        })
    }

    function saveSettings() {
        confirmModalTimer.stop()
        confirmDialog.close()
        if (ctrl.commitSave()) {
            dirtyToastShown = false
            showToast(
                "success",
                ctrl.strings["settings.saved"] || "Saved",
                ctrl.strings["settings.general.note"] || "",
                1800
            )
        } else if (!_externalDialogOpen) {
            showToast(
                "warning",
                ctrl.strings["settings.saveFailed"] || "Save failed",
                "",
                2800
            )
        }
    }

    function discardDraft(silent) {
        confirmModalTimer.stop()
        confirmDialog.close()
        ctrl.revertToSaved()
        refreshRows()
        dirtyToastShown = false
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
            if (!confirmDialog.visible && !confirmModalTimer.running) {
                showToast(
                    "warning",
                    ctrl.strings["settings.unsaved.title"] || "Unsaved Changes",
                    ctrl.strings["settings.unsaved.desc"] || "",
                    2600
                )
                confirmModalTimer.restart()
            }
        } else {
            confirmModalTimer.stop()
            confirmDialog.close()
            win.visible = false
        }
    }

    function discardAndClose() {
        discardDraft(true)
        win.visible = false
    }

    function saveAndClose() {
        confirmModalTimer.stop()
        confirmDialog.close()
        if (ctrl.commitSave()) {
            dirtyToastShown = false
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

    function syncGlobalFont() {
        if (ctrl.effectiveAppFont) {
            Utils.fontFamily = ctrl.effectiveAppFont
            win.font.family = ctrl.effectiveAppFont
        }
    }

    Connections {
        target: ctrl
        function onCardsChanged() { win.refreshRows() }
        function onFontChanged() { win.syncGlobalFont() }
        function onDirtyChanged() {
            if (!ctrl.dirty)
                win.dirtyToastShown = false
        }
        function onNtpSyncFinished(ok, message) {
            win.showToast(
                ok ? "success" : "warning",
                message || (ok ? "同步成功" : "同步失败"),
                ok && ctrl.ntpLastSync ? ctrl.ntpLastSync : "",
                2200
            )
        }
        function onFoldChanged(cardId, folded) {
            for (let i = 0; i < drawerModel.count; ++i) {
                if (drawerModel.get(i).cardId === cardId) {
                    drawerModel.setProperty(i, "folded", folded)
                    break
                }
            }
        }
        function onCardBehaviorChanged(cardId, key, value) {
            for (let i = 0; i < drawerModel.count; ++i) {
                if (drawerModel.get(i).cardId === cardId) {
                    drawerModel.setProperty(i, key, value)
                    break
                }
            }
        }
        function onConfigOpenFinished(ok, message) {
            win.showToast(
                ok ? "success" : "warning",
                ok
                    ? (ctrl.strings["settings.external.opened"] || "Opened in system editor")
                    : (ctrl.strings["settings.external.openFailed"] || "Failed to open config"),
                message || "",
                2400
            )
        }
        function onExternalChangesDetected(changedFiles, hasDraft) {
            if (!win.visible || !changedFiles || changedFiles.length === 0)
                return
            win.promptExternalChanges(changedFiles, hasDraft, false)
        }
        function onExternalSaveConflict(changedFiles) {
            if (!changedFiles || changedFiles.length === 0)
                return
            win.promptExternalChanges(changedFiles, true, true)
        }
        function onPluginsChanged() { win.refreshRows() }
        function onPluginOperationFinished(ok, message) {
            win.showToast(
                ok ? "success" : "warning",
                message || (ok ? "Success" : "Failed"),
                "",
                2600
            )
        }
    }

    property bool _externalDialogOpen: false

    function promptExternalChanges(changedFiles, hasDraft, fromSave) {
        if (_externalDialogOpen)
            return
        _externalDialogOpen = true
        externalChangeDialogLoader.active = true
        if (externalChangeDialogLoader.item) {
            externalChangeDialogLoader.item.openPrompt(changedFiles, Boolean(hasDraft), Boolean(fromSave))
        }
    }

    function forceSaveSettings() {
        confirmModalTimer.stop()
        confirmDialog.close()
        if (ctrl.forceCommitSave()) {
            dirtyToastShown = false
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

    property double _lastPageCheckMs: 0

    // 防打扰未保存提示：本轮修改中首次切换离开页面时温和提醒 1 次，之后不再重复打扰（关闭时仍有安全确认弹窗）
    Connections {
        target: navigationView
        function onPageChanged() {
            const nextPage = String(navigationView.currentPage || "")
            if (win.visible
                && !win.suppressPageToast
                && !win.dirtyToastShown
                && win.lastVisitedPage !== ""
                && nextPage !== win.lastVisitedPage
                && ctrl.dirty) {
                win.dirtyToastShown = true
                win.showToast(
                    "notice",
                    ctrl.strings["settings.unsaved"] || "Unsaved changes",
                    ctrl.strings["settings.general.note"] || "",
                    2000
                )
            }
            win.lastVisitedPage = nextPage
            if (win.visible) {
                const nowMs = Date.now()
                if (nowMs - win._lastPageCheckMs >= 2500) {
                    win._lastPageCheckMs = nowMs
                    Qt.callLater(function() { ctrl.checkExternalChanges() })
                }
            }
            // 连续快速点击侧栏时延后 GC 回收，避免在切页动画期间触发停顿
            reclaimTimer.fullReclaim = false
            reclaimTimer.interval = 1800
            reclaimTimer.restart()
        }
    }

    Timer {
        id: reclaimTimer
        interval: 480
        repeat: false
        property bool fullReclaim: false
        onTriggered: {
            if (typeof settingsHost !== "undefined" && settingsHost) {
                settingsHost.reclaimMemory(fullReclaim)
            } else {
                gc()
            }
        }
    }

    Timer {
        id: confirmModalTimer
        interval: 150
        repeat: false
        onTriggered: {
            if (win.visible && ctrl.dirty) {
                confirmDialog.open()
            }
        }
    }

    Component.onCompleted: {
        syncGlobalFont()
        lastVisitedPage = String(navigationView.currentPage || "")
        refreshRows()
    }

    function _consumeInitialTarget() {
        const target = initialCardId
        if (!target)
            return
        initialCardId = ""
        suppressPageToast = true
        if (target === "drawers") {
            if (String(navigationView.currentPage || "") !== String(drawersPageUrl))
                navigationView.push(drawersPageUrl)
        } else if (target === "plugins") {
            if (String(navigationView.currentPage || "") !== String(pluginsPageUrl))
                navigationView.push(pluginsPageUrl)
        } else {
            openDrawerDetail(target)
        }
        Qt.callLater(function() {
            win.lastVisitedPage = String(navigationView.currentPage || "")
            win.suppressPageToast = false
        })
    }

    onInitialCardIdChanged: {
        if (visible && initialCardId !== "") {
            _consumeInitialTarget()
        }
    }

    onActiveChanged: {
        if (active && visible) {
            ctrl.checkExternalChanges()
        }
    }

    onVisibleChanged: {
        confirmModalTimer.stop()
        confirmDialog.close()
        if (visible) {
            reclaimTimer.stop()
            syncGlobalFont()
            suppressPageToast = true
            refreshRows()
            if (initialCardId !== "") {
                _consumeInitialTarget()
            }
            Qt.callLater(function() {
                win.lastVisitedPage = String(navigationView.currentPage || "")
                win.suppressPageToast = false
                ctrl.checkExternalChanges()
            })
        } else {
            // 关闭总控后立即通知宿主销毁独立 QML 引擎与窗口，不再驻留后台占内存
            suppressPageToast = true
            navigationView.pushInProgress = false
            reclaimTimer.stop()
            if (typeof settingsHost !== "undefined" && settingsHost && typeof settingsHost.scheduleDestroy === "function") {
                settingsHost.scheduleDestroy()
            } else {
                reclaimTimer.fullReclaim = true
                reclaimTimer.interval = 500
                reclaimTimer.restart()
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

    // RinUI 原生 Windows 11 模态确认弹窗（柔和蓝/红按钮）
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
            QQC.Button {
                id: saveCloseBtn
                text: ctrl.strings["settings.unsaved.saveClose"] || "Save & Close"
                implicitWidth: Math.max(saveCloseLabel.implicitWidth + 28, 92)
                implicitHeight: 32
                hoverEnabled: true
                onClicked: win.saveAndClose()

                background: Rectangle {
                    radius: Theme.currentTheme.appearance.buttonRadius
                    color: ctrl.darkTheme
                        ? (saveCloseBtn.pressed ? "#3860A5FA" : (saveCloseBtn.hovered ? "#2E60A5FA" : "#2260A5FA"))
                        : (saveCloseBtn.pressed ? "#382563EB" : (saveCloseBtn.hovered ? "#292563EB" : "#1C2563EB"))
                    border.width: 1
                    border.color: ctrl.darkTheme ? "#5560A5FA" : "#452563EB"

                    Behavior on color { ColorAnimation { duration: 120 } }
                }

                contentItem: Text {
                    id: saveCloseLabel
                    text: saveCloseBtn.text
                    typography: Typography.Body
                    color: ctrl.darkTheme ? "#93C5FD" : "#1D4ED8"
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
            QQC.Button {
                id: discardBtn
                text: ctrl.strings["settings.unsaved.discard"] || "Discard"
                implicitWidth: Math.max(discardLabel.implicitWidth + 28, 84)
                implicitHeight: 32
                hoverEnabled: true
                onClicked: win.discardAndClose()

                background: Rectangle {
                    radius: Theme.currentTheme.appearance.buttonRadius
                    color: ctrl.darkTheme
                        ? (discardBtn.pressed ? "#38F87171" : (discardBtn.hovered ? "#2EF87171" : "#22F87171"))
                        : (discardBtn.pressed ? "#36DC2626" : (discardBtn.hovered ? "#26DC2626" : "#18DC2626"))
                    border.width: 1
                    border.color: ctrl.darkTheme ? "#55F87171" : "#40DC2626"

                    Behavior on color { ColorAnimation { duration: 120 } }
                }

                contentItem: Text {
                    id: discardLabel
                    text: discardBtn.text
                    typography: Typography.Body
                    color: ctrl.darkTheme ? "#FCA5A5" : "#B91C1C"
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
            Button {
                text: ctrl.strings["settings.unsaved.cancel"] || "Cancel"
                flat: true
                onClicked: confirmDialog.close()
            }
        }
    }

    // 外部编辑器修改检测弹窗（按需懒加载，关闭即销毁）
    Loader {
        id: externalChangeDialogLoader
        active: false
        sourceComponent: Dialog {
            id: externalChangeDialog
            parent: Overlay.overlay
            anchors.centerIn: parent
            modal: true
            property var changedFiles: []
            property bool hasDraft: false
            property bool fromSave: false

            title: ctrl.strings["settings.external.conflictTitle"] || "Configuration changed externally"

            function openPrompt(files, draft, saving) {
                changedFiles = files || []
                hasDraft = Boolean(draft)
                fromSave = Boolean(saving)
                open()
            }

            onClosed: {
                win._externalDialogOpen = false
                externalChangeDialogLoader.active = false
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 420
                spacing: 8

                Text {
                    Layout.fillWidth: true
                    typography: Typography.Body
                    wrapMode: Text.Wrap
                    color: Theme.currentTheme.colors.textSecondaryColor
                    text: externalChangeDialog.hasDraft
                        ? (ctrl.strings["settings.external.conflictDraftDesc"] || "Disk configuration was modified externally while you have unsaved changes. Choose how to proceed:")
                        : (ctrl.strings["settings.external.conflictCleanDesc"] || "Disk configuration was modified externally. Reload from disk to apply the latest changes?")
                }

                Text {
                    Layout.fillWidth: true
                    typography: Typography.Caption
                    wrapMode: Text.Wrap
                    color: Theme.currentTheme.colors.textAccentColor
                    text: (externalChangeDialog.changedFiles || []).join("\n")
                }
            }

            footer: DialogButtonBox {
                Button {
                    highlighted: !externalChangeDialog.hasDraft
                    text: externalChangeDialog.hasDraft
                        ? (ctrl.strings["settings.external.reloadDiscard"] || "Reload (discard draft)")
                        : (ctrl.strings["settings.external.reload"] || "Reload from disk")
                    onClicked: {
                        externalChangeDialog.accept()
                        if (ctrl.reloadFromDisk()) {
                            win.refreshRows()
                            win.showToast(
                                "success",
                                ctrl.strings["settings.external.reloaded"] || "Reloaded from disk",
                                "",
                                2000
                            )
                        }
                    }
                }

                Button {
                    visible: externalChangeDialog.hasDraft
                    highlighted: true
                    text: ctrl.strings["settings.external.overwriteDisk"] || "Keep draft & overwrite disk"
                    onClicked: {
                        externalChangeDialog.accept()
                        win.forceSaveSettings()
                    }
                }

                Button {
                    flat: true
                    text: ctrl.strings["settings.unsaved.cancel"] || "Cancel"
                    onClicked: externalChangeDialog.reject()
                }
            }
        }
    }
}
