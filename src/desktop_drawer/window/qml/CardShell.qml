import QtQuick
import QtQuick.Controls

Item {
    id: root

    width: 330
    height: folded ? 44 : liveHeight

    Behavior on height {
        enabled: !root.resizingHeight
        NumberAnimation { duration: 320; easing.type: Easing.OutCubic }
    }

    property var colors
    property string cardId: ""
    property string title: ""
    property int cardHeight: 126
    property int minHeight: 92
    property int maxHeight: 240
    property bool folded: false
    property bool hiddenCard: false
    property bool autoCollapse: false
    property int collapseDelay: 800
    property bool allowSwipe: true
    property int swipeThreshold: 48
    property int touchDeadzone: 12
    property bool canMoveUp: true
    property bool canMoveDown: true
    property string countdownTemplate: ""
    property var translations: ({})

    property real liveHeight: cardHeight
    property int remainingMs: 0
    property bool resizingHeight: false

    // 供主窗口动态裁剪窗口/输入区域：展开时取卡片实体，收起时只取右边缘标签。
    readonly property rect shapeRect: (folded && expandedLayer.opacity <= 0.02)
        ? Qt.rect(width - tab.width - 2, (height - tab.height) / 2 - 2, tab.width + 4, tab.height + 4)
        : Qt.rect(-2, -2, width + 4, height + 8)

    signal foldRequested()
    signal unfoldRequested()
    signal moveRequested(int delta)
    signal configureRequested()
    signal heightCommitted(int height)
    signal resizeStateChanged(bool resizing)

    visible: !hiddenCard

    function stopAutoCollapse() {
        countdownTimer.stop()
    }

    function startAutoCollapse() {
        if (!root.autoCollapse || root.folded || countdownTimer.running)
            return
        root.remainingMs = root.collapseDelay
        if (root.remainingMs > 0)
            countdownTimer.start()
    }

    onFoldedChanged: {
        if (folded)
            stopAutoCollapse()
    }

    onAutoCollapseChanged: {
        if (!autoCollapse)
            stopAutoCollapse()
        else if (!hoverHandler.hovered)
            startAutoCollapse()
    }

    HoverHandler {
        id: hoverHandler
        enabled: !root.folded
        onHoveredChanged: {
            if (hovered)
                root.stopAutoCollapse()
            else
                root.startAutoCollapse()
        }
    }

    Timer {
        id: countdownTimer
        interval: 100
        repeat: true
        onTriggered: {
            root.remainingMs = Math.max(0, root.remainingMs - interval)
            if (root.remainingMs <= 0) {
                stop()
                root.foldRequested()
            }
        }
    }

    // 卡片右滑收起：阈值 + 防误触死区均来自当前抽屉的行为配置。
    DragHandler {
        id: swipeHandler
        target: null
        xAxis.enabled: true
        yAxis.enabled: false
        enabled: !root.folded && root.allowSwipe && !root.resizingHeight

        property real lastDx: 0

        onActiveChanged: {
            if (active) {
                lastDx = 0
            } else {
                if (root.allowSwipe && lastDx > Math.max(root.swipeThreshold, root.touchDeadzone))
                    root.foldRequested()
                lastDx = 0
            }
        }
        onActiveTranslationChanged: lastDx = activeTranslation.x
    }

    // 展开态图层：折叠时整体右滑淡出并收缩高度，展开时反向滑入淡入。
    Item {
        id: expandedLayer
        anchors.fill: parent
        enabled: !root.folded
        opacity: root.folded ? 0 : 1
        x: root.folded ? 44 : 0

        Behavior on opacity { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
        Behavior on x { NumberAnimation { duration: 320; easing.type: Easing.OutQuart } }

    // ---------- 卡片阴影与底板 ----------
    Rectangle {
        id: cardShadow
        x: -1
        y: 5
        width: root.width + 2
        height: root.height
        radius: root.colors ? root.colors.cardRadius + 2 : 18
        color: root.colors ? root.colors.shadowColor : "#240F172A"
        z: 0
    }

    Rectangle {
        id: card
        anchors.fill: parent
        radius: root.colors ? root.colors.cardRadius : 16
        color: root.colors ? root.colors.cardBg : "#F5FFFFFF"
        border.color: root.colors ? root.colors.cardBorder : "#140F172A"
        border.width: 1
        z: 1
    }

    DemoCardContent {
        id: content
        anchors.fill: card
        anchors.leftMargin: 12
        anchors.rightMargin: 30
        anchors.topMargin: 8
        anchors.bottomMargin: 12
        cardId: root.cardId
        colors: root.colors
        translations: root.translations
        z: 2
    }

    // ---------- 悬停显露的微工具栏 ----------
    Rectangle {
        id: microBar
        visible: hoverHandler.hovered
        z: 8
        anchors.left: card.left
        anchors.top: card.top
        anchors.leftMargin: 10
        anchors.topMargin: 6
        height: 24
        width: microRow.implicitWidth + 10
        radius: 6
        color: root.colors ? root.colors.surfaceSolid : "#FFFFFF"
        border.color: root.colors ? root.colors.cardBorder : "#140F172A"
        border.width: 1

        Row {
            id: microRow
            anchors.centerIn: parent
            spacing: 2

            MicroButton {
                glyph: "↑"
                active: root.canMoveUp
                colors: root.colors
                onClicked: root.moveRequested(-1)
            }
            MicroButton {
                glyph: "↓"
                active: root.canMoveDown
                colors: root.colors
                onClicked: root.moveRequested(1)
            }
            MicroButton {
                glyph: "⚙"
                active: true
                colors: root.colors
                onClicked: root.configureRequested()
            }
        }
    }

    // ---------- 每卡固定的右上角收起按钮 ----------
    Rectangle {
        id: foldButton
        z: 9
        anchors.top: card.top
        anchors.right: card.right
        anchors.topMargin: 10
        anchors.rightMargin: 10
        width: 20
        height: 20
        radius: 5
        color: root.colors ? root.colors.cornerBtnBg : "#0F172A"
        scale: foldMouse.pressed ? 0.94 : (foldMouse.containsMouse ? 1.08 : 1.0)
        Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

        Text {
            anchors.centerIn: parent
            y: -2
            text: "›"
            color: root.colors ? root.colors.cornerBtnInk : "#FFFFFF"
            font.pixelSize: 18
            font.bold: true
        }

        MouseArea {
            id: foldMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.foldRequested()
        }
    }

    Rectangle {
        id: countdownPill
        visible: countdownTimer.running
        z: 9
        anchors.bottom: card.bottom
        anchors.right: card.right
        anchors.bottomMargin: 16
        anchors.rightMargin: 10
        height: 20
        width: countdownText.implicitWidth + 14
        radius: 10
        color: root.colors ? root.colors.warnBg : "#24F59E0B"

        Text {
            id: countdownText
            anchors.centerIn: parent
            text: (root.countdownTemplate || "{ms}ms").replace("{ms}", String(root.remainingMs))
            color: root.colors ? root.colors.warnInk : "#B45309"
            font.pixelSize: 10
            font.weight: Font.Medium
        }
    }

    // ---------- 底边调高把手 ----------
    Item {
        id: resizeHandle
        z: 10
        anchors.left: card.left
        anchors.right: card.right
        anchors.bottom: card.bottom
        height: 12

        Rectangle {
            anchors.centerIn: parent
            width: resizeMouse.pressed || resizeMouse.containsMouse ? 44 : 28
            height: 3
            radius: 2
            color: root.colors ? root.colors.inkSoft : "#94A3B8"
            opacity: resizeMouse.pressed ? 0.8 : (resizeMouse.containsMouse ? 0.55 : 0.28)
            Behavior on width { NumberAnimation { duration: 120 } }
        }

        MouseArea {
            id: resizeMouse
            anchors.fill: parent
            preventStealing: true
            hoverEnabled: true
            cursorShape: Qt.SizeVerCursor

            property real startSceneY: 0
            property real startHeight: 0

            onPressed: (mouse) => {
                const point = mapToItem(null, mouse.x, mouse.y)
                startSceneY = point.y
                startHeight = root.liveHeight
                root.resizingHeight = true
                root.resizeStateChanged(true)
                root.stopAutoCollapse()
            }
            onPositionChanged: (mouse) => {
                if (!pressed)
                    return
                const point = mapToItem(null, mouse.x, mouse.y)
                const next = Math.round(
                    Math.max(root.minHeight, Math.min(root.maxHeight, startHeight + (point.y - startSceneY)))
                )
                if (next !== root.liveHeight)
                    root.liveHeight = next
            }
            onReleased: {
                root.resizingHeight = false
                root.resizeStateChanged(false)
                root.heightCommitted(Math.round(root.liveHeight))
            }
            onCanceled: {
                root.resizingHeight = false
                root.resizeStateChanged(false)
                root.liveHeight = root.cardHeight
            }
        }
    }
    }  // expandedLayer

    // ---------- 收起态：右边缘小标签 ----------
    Rectangle {
        id: tab
        visible: opacity > 0.001
        opacity: root.folded ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: tabLabel.implicitWidth + 24
        height: 40
        radius: 12
        color: root.colors ? root.colors.tabBg : "#E0FFFFFF"
        border.color: root.colors ? root.colors.cardBorder : "#140F172A"
        border.width: 1
        z: 5

        Text {
            id: tabLabel
            anchors.centerIn: parent
            text: "‹  " + root.title + (root.autoCollapse ? "  ●" : "")
            color: root.colors ? root.colors.ink : "#0F172A"
            font.pixelSize: 13
            font.weight: Font.Medium
        }

        MouseArea {
            id: tabMouse
            anchors.fill: parent
            enabled: root.folded && tab.opacity > 0.5
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor

            property real pressX: 0

            onPressed: (mouse) => { pressX = mouse.x }
            onPositionChanged: (mouse) => {
                if (pressed && root.allowSwipe && (pressX - mouse.x) > root.swipeThreshold)
                    root.unfoldRequested()
            }
            onClicked: root.unfoldRequested()
        }
    }
}
