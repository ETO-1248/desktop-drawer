import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import RinUI as Rin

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
    property var translations: ({})
    property string bannerOverflowMode: "wrap"
    property string contentUrl: ""
    property var contentBridge: null
    property string backgroundImageUrl: ""

    property real liveHeight: cardHeight
    property bool resizingHeight: false

    // 供主窗口动态裁剪窗口/输入区域：展开时取卡片实体，收起时只取右边缘标签。
    readonly property rect shapeRect: (folded && expandedLayer.opacity <= 0.02)
        ? Qt.rect(width - tab.width - 2, (height - tab.height) / 2 - 2, tab.width + 4, tab.height + 4)
        : Qt.rect(-2, -2, width + 4, height + 4)

    signal foldRequested()
    signal unfoldRequested()
    signal moveRequested(int delta)
    signal configureRequested()
    signal heightCommitted(int height)
    signal resizeStateChanged(bool resizing, bool fromTop)
    signal bannerOverflowModeToggleRequested()

    visible: !hiddenCard

    onCardHeightChanged: {
        if (!resizingHeight)
            liveHeight = cardHeight
    }

    Component.onDestruction: {
        if (resizingHeight) {
            resizingHeight = false
            resizeStateChanged(false)
        }
    }

    function stopAutoCollapse() {
        autoCollapseTimer.stop()
    }

    function startAutoCollapse() {
        if (!root.autoCollapse || root.folded || root.resizingHeight || autoCollapseTimer.running)
            return
        if (root.collapseDelay > 0)
            autoCollapseTimer.restart()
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
        id: autoCollapseTimer
        interval: Math.max(50, root.collapseDelay)
        repeat: false
        onTriggered: {
            if (root.autoCollapse && !root.folded && !root.resizingHeight && !hoverHandler.hovered)
                root.foldRequested()
        }
    }

    readonly property bool moduleDragging: Boolean(moduleContentLoader.item && moduleContentLoader.item.draggingActive)

    // 卡片右滑收起：阈值 + 防误触死区均来自当前抽屉的行为配置；拖动中提供柔和跟手位移反馈。
    DragHandler {
        id: swipeHandler
        target: null
        xAxis.enabled: true
        yAxis.enabled: false
        enabled: !root.folded && root.allowSwipe && !root.resizingHeight && !root.moduleDragging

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

            // 可选抽屉背景图片（使用 layer 纹理源 + 圆角蒙版严格贴合抽屉圆角，配合透明度与可读性遮罩）
            Item {
                id: cardBgContainer
                visible: root.backgroundImageUrl !== "" && !root.hiddenCard
                anchors.fill: parent
                anchors.margins: 1

                Item {
                    id: cardBgSource
                    anchors.fill: parent
                    visible: false
                    layer.enabled: cardBgContainer.visible && cardBgImage.status === Image.Ready

                    Image {
                        id: cardBgImage
                        anchors.fill: parent
                        source: cardBgContainer.visible ? root.backgroundImageUrl : ""
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        cache: false
                    }
                }

                Rectangle {
                    id: cardBgMask
                    anchors.fill: parent
                    radius: Math.max(0, card.radius - 1)
                    color: "#FFFFFF"
                    visible: false
                    layer.enabled: cardBgContainer.visible && cardBgImage.status === Image.Ready
                }

                MultiEffect {
                    anchors.fill: parent
                    source: cardBgSource
                    maskEnabled: true
                    maskSource: cardBgMask
                    maskThresholdMin: 0.5
                    maskSpreadAtMin: 1.0
                    opacity: root.colors ? root.colors.drawerOpacity : 0.92
                    visible: cardBgImage.status === Image.Ready
                }
            }

            Rectangle {
                visible: cardBgContainer.visible && cardBgImage.status === Image.Ready
                anchors.fill: parent
                anchors.margins: 1
                radius: Math.max(0, card.radius - 1)
                color: Qt.alpha(root.colors ? root.colors.cardBg : "#F2FFFFFF", 0.32)
            }

            Rectangle {
                anchors.fill: parent
                anchors.margins: 1
                radius: Math.max(0, card.radius - 1)
                color: "transparent"
                border.width: 1
                border.color: root.colors ? root.colors.cardInnerHighlight : "#99FFFFFF"
            }
        }

        Loader {
            id: moduleContentLoader
            asynchronous: true
            active: !root.hiddenCard && root.contentUrl !== ""
            visible: status === Loader.Ready
            anchors.fill: card
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            anchors.topMargin: 10
            anchors.bottomMargin: 12
            source: root.contentUrl
            z: 2

            onLoaded: {
                if (item) {
                    if ("bridge" in item)
                        item.bridge = Qt.binding(function() { return root.contentBridge })
                    if ("colors" in item)
                        item.colors = Qt.binding(function() { return root.colors })
                    if ("translations" in item)
                        item.translations = Qt.binding(function() { return root.translations })
                }
            }
        }

        Loader {
            id: demoContentLoader
            active: !root.hiddenCard && root.contentUrl === ""
            visible: active
            anchors.fill: card
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            anchors.topMargin: 10
            anchors.bottomMargin: 12
            z: 2

            sourceComponent: DemoCardContent {
                cardId: root.cardId
                colors: root.colors
                translations: root.translations
                bannerOverflowMode: root.bannerOverflowMode
                onBannerOverflowModeToggleRequested: root.bannerOverflowModeToggleRequested()
            }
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
                    iconName: "ic_fluent_arrow_up_20_regular"
                    active: root.canMoveUp
                    colors: root.colors
                    onClicked: root.moveRequested(-1)
                }
                MicroButton {
                    iconName: "ic_fluent_arrow_down_20_regular"
                    active: root.canMoveDown
                    colors: root.colors
                    onClicked: root.moveRequested(1)
                }
                MicroButton {
                    iconName: "ic_fluent_settings_20_regular"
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
                ? (root.colors ? root.colors.cornerBtnHover : "#FFCBD5E1")
                : (root.colors ? root.colors.cornerBtnBg : "#E6E2E8F0")
            border.width: 1
            border.color: root.colors ? root.colors.cornerBtnBorder : "#260F172A"
            scale: foldMouse.pressed ? 0.92 : (foldMouse.containsMouse ? 1.06 : 1.0)

            Behavior on color { ColorAnimation { duration: 120 } }
            Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

            Rin.IconWidget {
                anchors.centerIn: parent
                icon: "ic_fluent_chevron_right_20_regular"
                size: 13
                color: root.colors ? root.colors.cornerBtnInk : "#334155"
            }

            MouseArea {
                id: foldMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.foldRequested()
            }
        }

        // ---------- 调高把手（普通卡片在底边；最底部可见卡片改到顶部居中，避免贴近任务栏不好拖） ----------
        Item {
            id: resizeHandle
            readonly property bool onTop: !root.canMoveDown
            z: onTop ? 7 : 10
            x: onTop ? Math.round((card.width - width) / 2) : 0
            y: onTop ? 0 : (card.height - height)
            width: onTop ? 108 : card.width
            height: 12

            Rectangle {
                anchors.centerIn: parent
                width: (resizeMouse.pressed || resizeMouse.containsMouse) ? 48 : 32
                height: 3
                radius: 2
                color: (resizeMouse.pressed || resizeMouse.containsMouse)
                    ? (root.colors ? root.colors.accent : "#2563EB")
                    : (root.colors ? root.colors.inkSoft : "#94A3B8")
                opacity: resizeMouse.pressed
                    ? 0.95
                    : (resizeMouse.containsMouse ? 0.80 : (hoverHandler.hovered ? 0.56 : 0.38))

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

                property real startGlobalY: 0
                property real startHeight: 0

                onPressed: (mouse) => {
                    startGlobalY = mapToGlobal(mouse.x, mouse.y).y
                    startHeight = root.liveHeight
                    root.resizingHeight = true
                    root.resizeStateChanged(true, resizeHandle.onTop)
                    root.stopAutoCollapse()
                }
                onPositionChanged: (mouse) => {
                    if (!pressed)
                        return
                    const currentGlobalY = mapToGlobal(mouse.x, mouse.y).y
                    const delta = resizeHandle.onTop
                        ? (startGlobalY - currentGlobalY)
                        : (currentGlobalY - startGlobalY)
                    const next = Math.round(
                        Math.max(root.minHeight, Math.min(root.maxHeight, startHeight + delta))
                    )
                    if (next !== root.liveHeight)
                        root.liveHeight = next
                }
                onReleased: {
                    root.resizingHeight = false
                    root.resizeStateChanged(false, resizeHandle.onTop)
                    root.heightCommitted(Math.round(root.liveHeight))
                }
                onCanceled: {
                    root.resizingHeight = false
                    root.resizeStateChanged(false, resizeHandle.onTop)
                    const next = Math.round(root.liveHeight)
                    if (next !== root.cardHeight)
                        root.heightCommitted(next)
                    else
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

                Rin.IconWidget {
                    anchors.verticalCenter: parent.verticalCenter
                    icon: "ic_fluent_chevron_left_20_regular"
                    size: 13
                    color: root.colors ? root.colors.accent : "#2563EB"
                }

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.title
                    color: root.colors ? root.colors.ink : "#0F172A"
                    font.family: ctrl.effectiveAppFont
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
