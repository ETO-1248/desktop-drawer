import QtQuick
import RinUI as Rin

Window {
    id: win
    objectName: "drawerRoot"

    flags: Qt.FramelessWindowHint | Qt.Tool | Qt.NoDropShadowWindowHint
    color: "transparent"
    visible: true
    width: 350
    height: 800
    title: ctrl.strings["app.title"] || "DeskDrawer"

    property bool cardResizing: false
    property bool topResizing: false
    property real lastColumnHeight: 0
    property bool foldAnimating: false
    property bool hostMaskUnlocked: false

    function syncDrawerFont() {
        if (ctrl.effectiveAppFont)
            Rin.Utils.fontFamily = ctrl.effectiveAppFont
    }

    onClosing: Qt.quit()

    function expectedVisibleCount() {
        const list = ctrl.cards || []
        let count = 0
        for (let i = 0; i < list.length; ++i) {
            if (!list[i].hidden)
                count += 1
        }
        return count
    }

    // 把所有可见卡片/标签的实际矩形交给宿主，用于精确窗口 mask（避免重建中、拖拽中或折叠动画中裁切卡片）。
    function pushShape() {
        if (win.cardResizing || win.foldAnimating)
            return

        const totalCards = ctrl.cards ? ctrl.cards.length : 0
        if (cardRepeater.count < totalCards) {
            scheduleShape(40)
            return
        }

        const expectedVisible = expectedVisibleCount()
        let seenVisible = 0
        const minY = Math.max(0, Math.floor(stage.y) - 4)
        const maxY = Math.min(win.height, Math.ceil(stage.y + stage.height) + 8)
        const rects = []

        for (let i = 0; i < cardRepeater.count; ++i) {
            const item = cardRepeater.itemAt(i)
            if (!item || !item.visible)
                continue
            seenVisible += 1
            if (item.width <= 0 || item.height <= 0) {
                scheduleShape(40)
                return
            }
            const local = item.shapeRect
            const point = item.mapToItem(null, local.x, local.y)
            const x1 = Math.floor(point.x)
            const y1 = Math.floor(point.y)
            const x2 = Math.ceil(point.x + local.width)
            const y2 = Math.ceil(point.y + local.height)
            const cy1 = Math.max(minY, y1)
            const cy2 = Math.min(maxY, y2)
            if (x2 > x1 && cy2 > cy1) {
                rects.push([x1, cy1, x2 - x1, cy2 - cy1])
            }
        }

        if (expectedVisible > 0 && seenVisible < expectedVisible) {
            scheduleShape(40)
            return
        }

        if (win.hostMaskUnlocked) {
            win.hostMaskUnlocked = false
            host.setResizing(false)
        }
        host.updateShape(Math.round(cardsColumn.height), rects)
    }

    // 靠底停靠时，在初始加载或切换停靠方向时滚到对应边界，保证目标边缘抽屉可见。
    function syncDockScroll() {
        if (ctrl.dockAnchor === "bottom")
            flick.contentY = Math.max(0, flick.contentHeight - flick.height)
        else
            flick.contentY = 0
    }

    // 日常高度变化或卡片重建后，只把滚动位置钳制到合法范围，避免把正在调高的卡片强行拽走。
    function clampScroll() {
        if (win.cardResizing)
            return
        const maxY = Math.max(0, flick.contentHeight - flick.height)
        if (flick.contentY > maxY)
            flick.contentY = maxY
        else if (flick.contentY < 0)
            flick.contentY = 0
    }

    function scheduleShape(delayMs) {
        if (win.cardResizing || win.foldAnimating)
            return
        const nextInterval = (delayMs === undefined) ? 35 : delayMs
        if (!shapeTimer.running) {
            shapeTimer.interval = nextInterval
            shapeTimer.start()
        }
    }

    function beginFoldTransition() {
        win.foldAnimating = true
        win.hostMaskUnlocked = true
        shapeTimer.stop()
        host.setResizing(true)
        foldSettleTimer.restart()
    }

    function refreshLayout(resetScroll) {
        if (resetScroll)
            syncDockScroll()
        else
            clampScroll()
        scheduleShape(35)
    }

    Component.onCompleted: {
        syncDrawerFont()
        Qt.callLater(function() { win.refreshLayout(true) })
    }
    onHeightChanged: scheduleShape(35)
    onWidthChanged: scheduleShape(35)

    Connections {
        target: ctrl
        function onCardsChanged() { win.scheduleShape(45) }
        function onFontChanged() { win.syncDrawerFont() }
        function onDockChanged() { Qt.callLater(function() { win.refreshLayout(true) }) }
        function onFoldChanged(cardId, folded) {
            for (let i = 0; i < cardRepeater.count; ++i) {
                const item = cardRepeater.itemAt(i)
                if (item && item.cardId === cardId) {
                    item.folded = folded
                    break
                }
            }
            win.beginFoldTransition()
        }
        function onCardHeightChanged(cardId, height) {
            for (let i = 0; i < cardRepeater.count; ++i) {
                const item = cardRepeater.itemAt(i)
                if (item && item.cardId === cardId) {
                    item.cardHeight = height
                    break
                }
            }
            win.scheduleShape(35)
        }
        function onCardBehaviorChanged(cardId, key, value) {
            for (let i = 0; i < cardRepeater.count; ++i) {
                const item = cardRepeater.itemAt(i)
                if (item && item.cardId === cardId) {
                    item[key] = value
                    break
                }
            }
        }
    }

    Timer {
        id: startupTimer
        interval: 60
        running: true
        repeat: false
        onTriggered: {
            win.syncDockScroll()
            win.pushShape()
        }
    }

    Timer {
        id: shapeTimer
        interval: 35
        repeat: false
        onTriggered: {
            win.clampScroll()
            win.pushShape()
        }
    }

    Timer {
        id: foldSettleTimer
        interval: 340
        repeat: false
        onTriggered: {
            win.foldAnimating = false
            win.clampScroll()
            win.pushShape()
        }
    }

    Timer {
        id: resizeEndTimer
        interval: 80
        repeat: false
        onTriggered: {
            if (win.cardResizing)
                return
            win.clampScroll()
            win.pushShape()
        }
    }

    property int appearanceTick: 0

    Connections {
        target: ctrl
        function onAppearanceChanged() { win.appearanceTick += 1 }
    }

    UiTheme {
        id: theme
        dark: ctrl.darkTheme
        drawerOpacity: ctrl.drawerOpacity
        customBaseColor: ctrl.effectiveDrawerBaseColor
    }

    Item {
        id: stage
        anchors.fill: parent
        anchors.topMargin: 12
        anchors.bottomMargin: 12

        Flickable {
            id: flick
            anchors.fill: parent
            clip: true
            contentWidth: width
            contentHeight: Math.max(height, cardsColumn.height)
            flickableDirection: Flickable.VerticalFlick
            boundsBehavior: Flickable.StopAtBounds
            // 空间足够时不需要也不允许上下滑动；只有内容确实超出可用高度才启用。
            interactive: contentHeight > height + 0.5 && !win.cardResizing
            onContentYChanged: win.scheduleShape(20)
            onHeightChanged: win.scheduleShape(35)

            // 整列抽屉一起靠顶或靠底；卡片顺序、间距保持不变。
            Column {
                id: cardsColumn
                width: flick.width - 14
                x: 2
                spacing: theme.cardSpacing
                y: ctrl.dockAnchor === "bottom" ? Math.max(0, flick.height - cardsColumn.height) : 0
                onHeightChanged: {
                    if (win.topResizing && win.lastColumnHeight > 0) {
                        const prevOverflow = Math.max(0, win.lastColumnHeight - flick.height)
                        const nextOverflow = Math.max(0, cardsColumn.height - flick.height)
                        const overflowDelta = nextOverflow - prevOverflow
                        if (overflowDelta !== 0) {
                            const maxY = Math.max(0, Math.max(flick.height, cardsColumn.height) - flick.height)
                            flick.contentY = Math.max(0, Math.min(maxY, flick.contentY + overflowDelta))
                        }
                    }
                    win.lastColumnHeight = cardsColumn.height
                    win.scheduleShape(35)
                }
                onYChanged: win.scheduleShape(35)

                Repeater {
                    id: cardRepeater
                    model: ctrl.cards
                    onCountChanged: win.scheduleShape(45)

                    delegate: CardShell {
                        width: cardsColumn.width
                        colors: theme
                        cardId: modelData.id
                        title: modelData.title
                        cardHeight: modelData.height
                        minHeight: modelData.minHeight
                        maxHeight: modelData.maxHeight
                        folded: modelData.folded
                        hiddenCard: modelData.hidden
                        autoCollapse: modelData.autoCollapse
                        collapseDelay: modelData.collapseDelay
                        allowSwipe: modelData.allowSwipe
                        swipeThreshold: modelData.swipeThreshold
                        touchDeadzone: modelData.touchDeadzone
                        canMoveUp: modelData.canMoveUp
                        canMoveDown: modelData.canMoveDown
                        translations: ctrl.strings
                        bannerOverflowMode: ctrl.bannerOverflowMode
                        contentUrl: ctrl.cardContentUrl(modelData.id)
                        contentBridge: ctrl.cardContentBridge(modelData.id)
                        backgroundImageUrl: {
                            const _tick = win.appearanceTick
                            return ctrl.cardBackgroundUrl(modelData.id)
                        }
                        visible: !modelData.hidden

                        onFoldRequested: ctrl.setFolded(modelData.id, true)
                        onUnfoldRequested: ctrl.setFolded(modelData.id, false)
                        onMoveRequested: (delta) => ctrl.moveBy(modelData.id, delta)
                        onConfigureRequested: ctrl.openSettings(modelData.id)
                        onHeightCommitted: (height) => ctrl.setCardHeight(modelData.id, height)
                        onBannerOverflowModeToggleRequested: ctrl.setBannerOverflowMode(
                            ctrl.bannerOverflowMode === "scroll" ? "wrap" : "scroll"
                        )
                        onResizeStateChanged: (resizing, fromTop) => {
                            win.cardResizing = resizing
                            win.topResizing = resizing && fromTop
                            win.lastColumnHeight = cardsColumn.height
                            if (resizing) {
                                win.hostMaskUnlocked = true
                                resizeEndTimer.stop()
                                shapeTimer.stop()
                                host.setResizing(true)
                            } else {
                                resizeEndTimer.restart()
                            }
                        }
                        onShapeRectChanged: win.scheduleShape(35)
                    }
                }
            }
        }
    }
}
