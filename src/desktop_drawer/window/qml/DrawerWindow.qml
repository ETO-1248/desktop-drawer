import QtQuick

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

    onClosing: Qt.quit()

    // 把所有可见卡片/标签的实际矩形交给宿主，用于动态缩窗与窗口 mask。
    function pushShape() {
        const rects = []
        for (let i = 0; i < cardRepeater.count; ++i) {
            const item = cardRepeater.itemAt(i)
            if (!item || !item.visible)
                continue
            const local = item.shapeRect
            const point = item.mapToItem(null, local.x, local.y)
            rects.push([
                Math.round(point.x),
                Math.round(point.y),
                Math.round(local.width),
                Math.round(local.height)
            ])
        }
        host.updateShape(Math.round(cardsColumn.height), rects)
    }

    // 靠底停靠时，即使内容超出可用高度，也默认滚到最底部，
    // 保证最底下那张抽屉可见、不会跑到屏幕外。
    function syncDockScroll() {
        if (ctrl.dockAnchor === "bottom")
            flick.contentY = Math.max(0, flick.contentHeight - flick.height)
        else
            flick.contentY = 0
    }

    function refreshLayout() {
        syncDockScroll()
        pushShape()
    }

    Component.onCompleted: Qt.callLater(refreshLayout)
    onHeightChanged: Qt.callLater(refreshLayout)
    onWidthChanged: Qt.callLater(refreshLayout)

    Connections {
        target: ctrl
        function onCardsChanged() { Qt.callLater(win.refreshLayout) }
        function onDockChanged() { Qt.callLater(win.refreshLayout) }
        function onFoldChanged(cardId, folded) {
            for (let i = 0; i < cardRepeater.count; ++i) {
                const item = cardRepeater.itemAt(i)
                if (item && item.cardId === cardId) {
                    item.folded = folded
                    break
                }
            }
            Qt.callLater(win.refreshLayout)
        }
    }

    Timer {
        interval: 0
        running: true
        repeat: false
        onTriggered: win.refreshLayout()
    }

    UiTheme {
        id: theme
        dark: ctrl.darkTheme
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
            onContentYChanged: Qt.callLater(win.pushShape)
            onHeightChanged: Qt.callLater(win.refreshLayout)

            // 整列抽屉一起靠顶或靠底；卡片顺序、间距保持不变。
            Column {
                id: cardsColumn
                width: flick.width - 14
                x: 2
                spacing: theme.cardSpacing
                y: ctrl.dockAnchor === "bottom" ? Math.max(0, flick.height - cardsColumn.height) : 0
                onHeightChanged: Qt.callLater(win.refreshLayout)
                onYChanged: Qt.callLater(win.refreshLayout)

                Repeater {
                    id: cardRepeater
                    model: ctrl.cards
                    onCountChanged: Qt.callLater(win.refreshLayout)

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
                        countdownTemplate: ctrl.strings["drawer.countdown"] || ""
                        visible: !modelData.hidden

                        onFoldRequested: ctrl.setFolded(modelData.id, true)
                        onUnfoldRequested: ctrl.setFolded(modelData.id, false)
                        onMoveRequested: (delta) => ctrl.moveBy(modelData.id, delta)
                        onConfigureRequested: ctrl.openSettings(modelData.id)
                        onHeightCommitted: (height) => ctrl.setCardHeight(modelData.id, height)
                        onResizeStateChanged: (resizing) => win.cardResizing = resizing
                        onShapeRectChanged: Qt.callLater(win.pushShape)
                    }
                }
            }
        }
    }
}
