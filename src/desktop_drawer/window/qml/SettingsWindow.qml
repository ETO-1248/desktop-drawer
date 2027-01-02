import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as QQC
import QtQuick.Layouts
import RinUI

// 标准 Windows 11 设置窗口（RinUI FluentWindowBase）：原生标题栏 + 最多 3 条 Toast 队列 + 轻量 Fluent 侧栏 + O(1) 页面缓存池
FluentWindowBase {
    id: win
    objectName: "settingsWindow"

    width: 960
    height: 760
    minimumWidth: 640
    minimumHeight: 480
    visible: false
    title: ctrl.strings["settings.title"] || "DeskDrawer"
    icon: ctrl.appIconUrl
    titleEnabled: true
    titleBarHeight: Theme.currentTheme.appearance.windowTitleBarHeight

    // 显式保留标准 Windows 窗口三键（最小化、最大化/还原、关闭）
    minimizeVisible: true
    maximizeVisible: true
    closeVisible: true
    minimizeEnabled: true
    closeEnabled: true

    property string initialCardId: ""
    property string selectedCardId: ""
    property string currentRoute: "drawers"
    property bool drawersExpanded: true
    property var visitedRoutes: ({ "drawers": true })
    property string lastVisitedPage: ""
    property bool suppressPageToast: false
    // 温和防打扰策略：单次未保存周期内，离开页面最多只轻提示 1 次，避免每次切页重复弹窗
    property bool dirtyToastShown: false
    property bool _externalDialogOpen: false

    readonly property url drawersPageUrl: Qt.resolvedUrl("settings_pages/DrawersPage.qml")
    readonly property url pluginsPageUrl: Qt.resolvedUrl("settings_pages/PluginsPage.qml")
    readonly property url drawerDetailPageUrl: Qt.resolvedUrl("settings_pages/DrawerDetailPage.qml")
    readonly property url timeSyncPageUrl: Qt.resolvedUrl("settings_pages/TimeSyncPage.qml")
    readonly property url appearancePageUrl: Qt.resolvedUrl("settings_pages/AppearancePage.qml")
    readonly property url generalPageUrl: Qt.resolvedUrl("settings_pages/GeneralPage.qml")
    readonly property url aboutPageUrl: Qt.resolvedUrl("settings_pages/AboutPage.qml")
    property alias drawerModel: drawerModel

    // 追踪官方抽屉 ID 顺序，避免调节滑块/开关时重建侧栏子菜单
    readonly property string officialOrderKey: {
        const cards = ctrl.cards || []
        const ids = []
        for (let i = 0; i < cards.length; ++i) {
            if (cards[i].source !== "third_party")
                ids.push(cards[i].id)
        }
        return ids.join(",")
    }

    readonly property var officialCardIds: officialOrderKey ? officialOrderKey.split(",") : []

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

    function _markVisited(routeKey) {
        if (visitedRoutes && visitedRoutes[routeKey])
            return
        const next = Object.assign({}, visitedRoutes || {})
        next[routeKey] = true
        visitedRoutes = next
    }

    function navigateTo(routeKey) {
        if (!routeKey)
            return
        const prev = currentRoute + (currentRoute === "drawerDetail" ? (":" + selectedCardId) : "")
        _markVisited(routeKey)
        currentRoute = routeKey
        const next = currentRoute + (currentRoute === "drawerDetail" ? (":" + selectedCardId) : "")
        _onRouteSwitched(prev, next)
    }

    function openDrawerDetail(cardId) {
        if (!cardId)
            return
        const prev = currentRoute + (currentRoute === "drawerDetail" ? (":" + selectedCardId) : "")
        selectedCardId = cardId
        _markVisited("drawerDetail")
        currentRoute = "drawerDetail"
        const next = "drawerDetail:" + cardId
        _onRouteSwitched(prev, next)
    }

    function _onRouteSwitched(prevKey, nextKey) {
        if (win.visible
            && !win.suppressPageToast
            && !win.dirtyToastShown
            && prevKey !== ""
            && nextKey !== prevKey
            && ctrl.dirty) {
            win.dirtyToastShown = true
            win.showToast(
                "notice",
                ctrl.strings["settings.unsaved"] || "Unsaved changes",
                ctrl.strings["settings.general.note"] || "",
                2000
            )
        }
        win.lastVisitedPage = nextKey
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

    function _consumeInitialTarget() {
        const target = initialCardId
        if (!target)
            return
        initialCardId = ""
        suppressPageToast = true
        if (target === "drawers") {
            navigateTo("drawers")
        } else if (target === "plugins") {
            navigateTo("plugins")
        } else if (target === "appearance") {
            navigateTo("appearance")
        } else {
            openDrawerDetail(target)
        }
        Qt.callLater(function() {
            win.suppressPageToast = false
        })
    }

    Component.onCompleted: {
        syncGlobalFont()
        lastVisitedPage = currentRoute
        refreshRows()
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
            _markVisited(currentRoute)
            refreshRows()
            if (initialCardId !== "") {
                _consumeInitialTarget()
            }
            Qt.callLater(function() {
                win.suppressPageToast = false
                ctrl.checkExternalChanges()
                prewarmTimer.restart()
            })
        } else {
            prewarmTimer.stop()
            suppressPageToast = true
            reclaimTimer.restart()
        }
    }

    onClosing: (close) => {
        close.accepted = false
        requestClose()
    }

    // 侧栏菜单项内联组件（极简轻量 Fluent 风格，带顺滑悬停/指示条/箭头旋转动画）
    component FastNavItem: Rectangle {
        id: navBtn
        property string iconName: ""
        property string labelText: ""
        property bool active: false
        property bool compact: false
        property bool indented: false
        property bool expandable: false
        property bool expanded: false
        signal clicked()
        signal toggleExpand()

        Layout.fillWidth: true
        implicitHeight: indented ? 34 : 38
        radius: 6
        color: active
            ? Theme.currentTheme.colors.subtleSecondaryColor
            : (navHover.containsMouse ? Theme.currentTheme.colors.subtleTertiaryColor : "transparent")

        Behavior on color { ColorAnimation { duration: 120 } }

        // Win11 左侧强调色指示条（平滑伸缩入场）
        Rectangle {
            visible: height > 0.5
            anchors.left: parent.left
            anchors.leftMargin: 2
            anchors.verticalCenter: parent.verticalCenter
            width: 3
            height: navBtn.active ? 16 : 0
            opacity: navBtn.active ? 1.0 : 0.0
            radius: 2
            color: Theme.currentTheme.colors.primaryColor

            Behavior on height { NumberAnimation { duration: 170; easing.type: Easing.OutCubic } }
            Behavior on opacity { NumberAnimation { duration: 130; easing.type: Easing.OutQuad } }
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: navBtn.compact ? 0 : (navBtn.indented ? 30 : 12)
            anchors.rightMargin: navBtn.compact ? 0 : 8
            spacing: 10

            IconWidget {
                Layout.alignment: navBtn.compact ? (Qt.AlignHCenter | Qt.AlignVCenter) : Qt.AlignVCenter
                Layout.fillWidth: navBtn.compact
                icon: navBtn.iconName
                size: navBtn.indented ? 16 : 18
                color: navBtn.active
                    ? Theme.currentTheme.colors.primaryColor
                    : Theme.currentTheme.colors.textColor
            }

            Text {
                visible: !navBtn.compact
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                typography: navBtn.indented ? Typography.Caption : Typography.Body
                elide: Text.ElideRight
                color: Theme.currentTheme.colors.textColor
                text: navBtn.labelText
            }

            Item {
                visible: navBtn.expandable && !navBtn.compact
                Layout.preferredWidth: 24
                Layout.preferredHeight: 24
                Layout.alignment: Qt.AlignVCenter

                IconWidget {
                    anchors.centerIn: parent
                    icon: "ic_fluent_chevron_down_20_regular"
                    size: 13
                    rotation: navBtn.expanded ? 180 : 0
                    color: Theme.currentTheme.colors.textSecondaryColor

                    Behavior on rotation { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: navBtn.toggleExpand()
                }
            }
        }

        MouseArea {
            id: navHover
            anchors.fill: parent
            anchors.rightMargin: (navBtn.expandable && !navBtn.compact) ? 30 : 0
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: navBtn.clicked()
        }
    }

    // 单页缓存槽内联组件（O(1) 缓存 + 动画期间临时启用单纹理 GPU 合成，结束后关闭保持 HiDPI 锐利字体）
    component CachedPageSlot: Loader {
        id: slot
        property string routeKey: ""
        property string animToken: ""
        readonly property bool isCurrent: win.currentRoute === routeKey
        readonly property bool readyToShow: isCurrent && status === Loader.Ready

        anchors.fill: parent
        asynchronous: true
        active: Boolean(win.visitedRoutes && win.visitedRoutes[routeKey])
        visible: readyToShow
        enabled: readyToShow
        opacity: 1.0

        // 仅在 180ms 入场动画期间启用单纹理离屏合成，避免逐节点透明度重绘造成的卡顿，结束后自动关闭保证文字清晰
        layer.enabled: enterAnim.running
        layer.smooth: true

        transform: Translate {
            id: pageSlide
            y: 0
        }

        ParallelAnimation {
            id: enterAnim
            NumberAnimation {
                target: pageSlide
                property: "y"
                from: 18
                to: 0
                duration: 180
                easing.type: Easing.OutCubic
            }
            NumberAnimation {
                target: slot
                property: "opacity"
                from: 0.0
                to: 1.0
                duration: 150
                easing.type: Easing.OutQuad
            }
        }

        function playEnter() {
            if (!readyToShow)
                return
            enterAnim.stop()
            pageSlide.y = 18
            slot.opacity = 0.0
            enterAnim.start()
        }

        onReadyToShowChanged: {
            if (readyToShow) {
                playEnter()
            } else {
                enterAnim.stop()
                pageSlide.y = 0
                slot.opacity = 1.0
            }
        }

        // 复用同一 DrawerDetailPage 切换不同抽屉时同样播放柔和上浮淡入
        onAnimTokenChanged: {
            if (readyToShow && animToken !== "")
                playEnter()
        }
    }

    // FluentWindowBase.content 映射到 contentArea.children（仅接受 QQuickItem）：
    // 因此仅放置唯一视觉根节点 fastShell（anchors.fill: parent），所有非视觉对象均挂载在其 data 内
    Item {
        id: fastShell
        anchors.fill: parent
        readonly property bool compactMode: win.width < 720

        RowLayout {
            anchors.fill: parent
            anchors.rightMargin: 6
            anchors.bottomMargin: 6
            spacing: 0

            // 左侧 Fluent 导航栏
            Item {
                Layout.preferredWidth: fastShell.compactMode ? 54 : 246
                Layout.fillHeight: true

                Behavior on Layout.preferredWidth {
                    NumberAnimation { duration: 180; easing.type: Easing.OutCubic }
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 6
                    anchors.rightMargin: 6
                    anchors.topMargin: 4
                    anchors.bottomMargin: 6
                    spacing: 2

                    // 上部可滚动导航列表（抽屉及子项 / 插件 / 时间与校时 / 外观）
                    Flickable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        contentWidth: width
                        contentHeight: topNavCol.implicitHeight
                        boundsBehavior: Flickable.StopAtBounds

                        ColumnLayout {
                            id: topNavCol
                            width: parent.width
                            spacing: 2

                            FastNavItem {
                                iconName: "ic_fluent_panel_right_20_regular"
                                labelText: ctrl.strings["settings.tab.drawers"] || "Drawers"
                                active: win.currentRoute === "drawers"
                                compact: fastShell.compactMode
                                expandable: true
                                expanded: win.drawersExpanded
                                onClicked: win.navigateTo("drawers")
                                onToggleExpand: win.drawersExpanded = !win.drawersExpanded
                            }

                            // 官方抽屉子项（平滑展开/收起动画 + 复用同一 DrawerDetailPage 实例）
                            Item {
                                Layout.fillWidth: true
                                Layout.preferredHeight: (win.drawersExpanded && !fastShell.compactMode)
                                    ? drawerSubCol.implicitHeight : 0
                                opacity: (win.drawersExpanded && !fastShell.compactMode) ? 1.0 : 0.0
                                visible: Layout.preferredHeight > 0.5
                                clip: true

                                Behavior on Layout.preferredHeight {
                                    NumberAnimation { duration: 190; easing.type: Easing.OutCubic }
                                }
                                Behavior on opacity {
                                    NumberAnimation { duration: 150; easing.type: Easing.OutQuad }
                                }

                                ColumnLayout {
                                    id: drawerSubCol
                                    width: parent.width
                                    spacing: 1

                                    Repeater {
                                        model: win.officialCardIds

                                        delegate: FastNavItem {
                                            iconName: win.moduleIconName(modelData)
                                            labelText: win.cardTitle(modelData)
                                            active: win.currentRoute === "drawerDetail" && win.selectedCardId === modelData
                                            compact: false
                                            indented: true
                                            onClicked: win.openDrawerDetail(modelData)
                                        }
                                    }
                                }
                            }

                            FastNavItem {
                                iconName: "ic_fluent_puzzle_piece_20_regular"
                                labelText: ctrl.strings["settings.tab.plugins"] || "Plugins"
                                active: win.currentRoute === "plugins"
                                compact: fastShell.compactMode
                                onClicked: win.navigateTo("plugins")
                            }

                            FastNavItem {
                                iconName: "ic_fluent_clock_alarm_20_regular"
                                labelText: ctrl.strings["settings.tab.time"] || "Time & Sync"
                                active: win.currentRoute === "time"
                                compact: fastShell.compactMode
                                onClicked: win.navigateTo("time")
                            }

                            FastNavItem {
                                iconName: "ic_fluent_color_20_regular"
                                labelText: ctrl.strings["settings.tab.appearance"] || "Appearance"
                                active: win.currentRoute === "appearance"
                                compact: fastShell.compactMode
                                onClicked: win.navigateTo("appearance")
                            }
                        }
                    }

                    // 分隔线
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.leftMargin: 8
                        Layout.rightMargin: 8
                        Layout.topMargin: 4
                        Layout.bottomMargin: 4
                        height: 1
                        color: Theme.currentTheme.colors.dividerBorderColor
                    }

                    // 底部固定项：通用 + 关于
                    FastNavItem {
                        iconName: "ic_fluent_settings_20_regular"
                        labelText: ctrl.strings["settings.tab.general"] || "General"
                        active: win.currentRoute === "general"
                        compact: fastShell.compactMode
                        onClicked: win.navigateTo("general")
                    }

                    FastNavItem {
                        iconName: "ic_fluent_info_20_regular"
                        labelText: ctrl.strings["settings.tab.about"] || "About"
                        active: win.currentRoute === "about"
                        compact: fastShell.compactMode
                        onClicked: win.navigateTo("about")
                    }
                }
            }

            // 右侧圆角内容画布（O(1) 缓存池 + Win11 上浮淡入动画）
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 8
                clip: true
                color: Theme.currentTheme.colors.layerColor || (ctrl.darkTheme ? "#202020" : "#F9F9F9")
                border.width: 1
                border.color: Theme.currentTheme.colors.cardBorderColor

                CachedPageSlot {
                    routeKey: "drawers"
                    source: win.drawersPageUrl
                }
                CachedPageSlot {
                    routeKey: "plugins"
                    source: win.pluginsPageUrl
                }
                CachedPageSlot {
                    routeKey: "time"
                    source: win.timeSyncPageUrl
                }
                CachedPageSlot {
                    routeKey: "appearance"
                    source: win.appearancePageUrl
                }
                CachedPageSlot {
                    routeKey: "general"
                    source: win.generalPageUrl
                }
                CachedPageSlot {
                    routeKey: "about"
                    source: win.aboutPageUrl
                }
                CachedPageSlot {
                    routeKey: "drawerDetail"
                    animToken: win.selectedCardId
                    source: win.drawerDetailPageUrl
                }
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

        // 窗口打开后按 120ms 间隔在后台依次预热其余顶层页面，确保首次点击任意选项卡同样 0 卡顿、60fps 丝滑入场
        Timer {
            id: prewarmTimer
            interval: 120
            repeat: true
            property var queue: ["plugins", "time", "appearance", "general", "about"]
            onTriggered: {
                if (!win.visible) {
                    stop()
                    return
                }
                for (let i = 0; i < queue.length; ++i) {
                    const key = queue[i]
                    if (!win.visitedRoutes || !win.visitedRoutes[key]) {
                        win._markVisited(key)
                        return
                    }
                }
                stop()
            }
        }

        // 仅在窗口关闭后延迟释放缓存页与 GPU 离屏资源，打开期间切页零 GC 停顿
        Timer {
            id: reclaimTimer
            interval: 2500
            repeat: false
            onTriggered: {
                if (!win.visible) {
                    const keep = {}
                    keep[win.currentRoute] = true
                    win.visitedRoutes = keep
                    if (typeof settingsHost !== "undefined" && settingsHost) {
                        settingsHost.reclaimMemory(true)
                    } else {
                        gc()
                    }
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
            parent: Overlay.overlay
            anchors.centerIn: parent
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
}
