import QtQuick
import QtQuick.Controls

Item {
    id: root

    width: 330
    height: folded ? 44 : liveHeight

    Behavior on height {
        enabled: !root.resizingHeight
        NumberAnimation { duration: 280; easing.type: Easing.OutCubic }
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

    // 供主窗口动态裁剪窗口/输入区域：展开时取卡片实体与阴影，收起时只取右边缘标签。
    readonly property rect shapeRect: (folded && expandedLayer.opacity <= 0.02)
        ? Qt.rect(width - tab.width - 6, (height - tab.height) / 2 - 3, tab.width + 8, tab.height + 8)
        : Qt.rect(-4, -2, width + 8, height + 10)

    signal foldRequested()
    signal unfoldRequested()
    signal moveRequested(int delta)
    signal configureRequested()
    signal heightCommitted(int height)
    signal resizeStateChanged(bool resizing)

    visible: !hiddenCard

    onCardHeightChanged: {
        if (!resizingHeight)
            liveHeight = cardHeight
    }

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

    // 卡片右滑收起：阈值 + 防误触死区均来自当前抽屉的行为配置；拖动中提供柔和跟手位移反馈。
    DragHandler {
        id: swipeHandler
        target: null
        xAxis.enabled: true
        yAxis.enabled: false
        enabled: !root.folded && root.allowSwipe && !root.resizingHeight

        property real lastDx: 0
        readonly property real visualOffset: (active && lastDx > root.touchDeadzone)
            ? Math.min((lastDx - root.touchDeadzone) * 0.45, 72)
            : 0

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
        opacity: root.folded ? 0 : (swipeHandler.visualOffset > 0 ? Math.max(0.55, 1 - swipeHandler.visualOffset / 160) : 1)
        x: root.folded ? 48 : swipeHandler.visualOffset

        Behavior on opacity {
            enabled: !swipeHandler.active
            NumberAnimation { duration: 260; easing.type: Easing.OutCubic }
        }
        Behavior on x {
            enabled: !swipeHandler.active
            NumberAnimation { duration: 280; easing.type: Easing.OutQuart }
        }

        // ---------- 双层柔和投影（无外部着色器依赖） ----------
        Rectangle {
            id: cardAmbientShadow
            x: -2
            y: 6
            width: root.width + 4
            height: root.height + 2
            radius: (root.colors ? root.colors.cardRadius : 20) + 3
            color: root.colors ? root.colors.shadowAmbient : "#0C0F172A"
            z: 0
        }

        Rectangle {
            id: cardShadow
            x: 0
            y: 3
            width: root.width
            height: root.height
            radius: (root.colors ? root.colors.cardRadius : 20) + 1
            color: root.colors ? root.colors.shadowColor : "#180F172A"
            z: 0
        }

        // ---------- 主卡片表面与内高光描边 ----------
        Rectangle {
            id: card
            anchors.fill: parent
            radius: root.colors ? root.colors.cardRadius : 20
            color: hoverHandler.hovered
                ? (root.colors ? root.colors.cardBgHover : "#FAFFFFFF")
                : (root.colors ? root.colors.cardBg : "#F2FFFFFF")
            border.color: root.resizingHeight
                ? (root.colors ? root.colors.accentBorder : "#442563EB")
                : (root.colors ? root.colors.cardBorder : "#160F172A")
            border.width: 1
            z: 1

            Behavior on color { ColorAnimation { duration: 150 } }
            Behavior on border.color { ColorAnimation { duration: 150 } }

            Rectangle {
                anchors.fill: parent
                anchors.margins: 1
                radius: Math.max(0, card.radius - 1)
                color: "transparent"
                border.width: 1
                border.color: root.colors ? root.colors.cardInnerHighlight : "#99FFFFFF"
            }
        }

        DemoCardContent {
            id: content
            anchors.fill: card
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            anchors.topMargin: 10
            anchors.bottomMargin: 12
            cardId: root.cardId
            colors: root.colors
            translations: root.translations
            z: 2
        }

        // ---------- 悬停渐显微工具栏 ----------
        Rectangle {
            id: microBar
            visible: opacity > 0.01
            opacity: hoverHandler.hovered && !root.resizingHeight ? 1.0 : 0.0
            z: 8
            anchors.left: card.left
            anchors.top: card.top
            anchors.leftMargin: 10
            anchors.topMargin: 8
            height: 26
            width: microRow.implicitWidth + 10
            radius: 8
            color: root.colors ? root.colors.surfaceSolid : "#FFFFFF"
            border.color: root.colors ? root.colors.cardBorder : "#160F172A"
            border.width: 1

            Behavior on opacity { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }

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
                Item {
                    visible: root.autoCollapse
                    width: 12
                    height: 22

                    Rectangle {
                        anchors.centerIn: parent
                        width: 6
                        height: 6
                        radius: 3
                        color: root.colors ? root.colors.accent : "#2563EB"
                    }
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
            width: 22
            height: 22
            radius: 7
            color: foldMouse.containsMouse
                ? (root.colors ? root.colors.cornerBtnHover : "#0F172A")
                : (root.colors ? root.colors.cornerBtnBg : "#E81E293B")
            scale: foldMouse.pressed ? 0.92 : (foldMouse.containsMouse ? 1.06 : 1.0)

            Behavior on color { ColorAnimation { duration: 120 } }
            Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

            Text {
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -1
                text: "›"
                color: root.colors ? root.colors.cornerBtnInk : "#FFFFFF"
                font.pixelSize: 16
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

        // ---------- 自动收起倒计时提示胶囊 ----------
        Rectangle {
            id: countdownPill
            visible: countdownTimer.running
            z: 9
            anchors.bottom: card.bottom
            anchors.right: card.right
            anchors.bottomMargin: 14
            anchors.rightMargin: 12
            height: 20
            width: countdownText.implicitWidth + 14
            radius: 10
            color: root.colors ? root.colors.warnBg : "#20F59E0B"
            border.width: 1
            border.color: root.colors ? root.colors.warnBorder : "#40D97706"

            Text {
                id: countdownText
                anchors.centerIn: parent
                text: (root.countdownTemplate || "{ms}ms").replace("{ms}", String(root.remainingMs))
                color: root.colors ? root.colors.warnInk : "#B45309"
                font.pixelSize: 10
                font.weight: Font.DemiBold
            }
        }

        // ---------- 底边调高把手（静止隐身，悬停渐显） ----------
        Item {
            id: resizeHandle
            z: 10
            anchors.left: card.left
            anchors.right: card.right
            anchors.bottom: card.bottom
            height: 12

            Rectangle {
                anchors.centerIn: parent
                width: (resizeMouse.pressed || resizeMouse.containsMouse) ? 48 : 30
                height: 3
                radius: 2
                color: (resizeMouse.pressed || resizeMouse.containsMouse)
                    ? (root.colors ? root.colors.accent : "#2563EB")
                    : (root.colors ? root.colors.inkSoft : "#94A3B8")
                opacity: resizeMouse.pressed
                    ? 0.9
                    : (resizeMouse.containsMouse ? 0.72 : (hoverHandler.hovered ? 0.34 : 0.0))

                Behavior on width { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
                Behavior on opacity { NumberAnimation { duration: 140 } }
                Behavior on color { ColorAnimation { duration: 120 } }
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
    }

    // ---------- 收起态：右边缘小标签 ----------
    Item {
        id: tab
        visible: opacity > 0.001
        opacity: root.folded ? 1 : 0
        anchors.right: parent.right
        anchors.rightMargin: tabMouse.containsMouse ? 3 : 0
        anchors.verticalCenter: parent.verticalCenter
        width: tabRow.implicitWidth + 24
        height: 38
        z: 5

        Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
        Behavior on anchors.rightMargin { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }

        Rectangle {
            x: 0
            y: 2
            width: parent.width
            height: parent.height
            radius: 13
            color: root.colors ? root.colors.shadowColor : "#180F172A"
        }

        Rectangle {
            id: tabSurface
            anchors.fill: parent
            radius: 12
            color: tabMouse.containsMouse
                ? (root.colors ? root.colors.tabBgHover : "#FAFFFFFF")
                : (root.colors ? root.colors.tabBg : "#EBFFFFFF")
            border.color: tabMouse.containsMouse
                ? (root.colors ? root.colors.accentBorder : "#442563EB")
                : (root.colors ? root.colors.cardBorder : "#160F172A")
            border.width: 1
            scale: tabMouse.pressed ? 0.96 : 1.0

            Behavior on color { ColorAnimation { duration: 120 } }
            Behavior on border.color { ColorAnimation { duration: 120 } }
            Behavior on scale { NumberAnimation { duration: 90 } }

            Row {
                id: tabRow
                anchors.centerIn: parent
                spacing: 6

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.verticalCenterOffset: -1
                    text: "‹"
                    color: root.colors ? root.colors.accent : "#2563EB"
                    font.pixelSize: 15
                    font.bold: true
                }

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.title
                    color: root.colors ? root.colors.ink : "#0F172A"
                    font.pixelSize: 12
                    font.weight: Font.Medium
                }

                Rectangle {
                    visible: root.autoCollapse
                    anchors.verticalCenter: parent.verticalCenter
                    width: 6
                    height: 6
                    radius: 3
                    color: root.colors ? root.colors.accent : "#2563EB"
                }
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
}
