import QtQuick
import RinUI as Rin

// 官方文字/标语模块卡片视图（大字号 Markdown + 自动换行 / 横向无缝滚动 + 安全外链）
Item {
    id: root

    property var bridge: null
    property var colors
    property var translations: ({})

    readonly property color ink: colors ? colors.ink : "#0F172A"
    readonly property color inkMuted: colors ? colors.inkMuted : "#475569"
    readonly property color inkSoft: colors ? colors.inkSoft : "#94A3B8"
    readonly property color accent: colors ? colors.accent : "#2563EB"
    readonly property color accentSoft: colors ? colors.accentSoft : "#1A2563EB"
    readonly property color surfaceSubtle: colors ? colors.surfaceSubtle : "#F0F4F8FB"
    readonly property bool darkMode: colors ? colors.dark : false

    readonly property string overflowMode: bridge ? bridge.overflowMode : "wrap"
    readonly property int fontSize: bridge ? bridge.fontSize : 20
    readonly property int rotateSec: bridge ? bridge.rotateIntervalSec : 7
    readonly property string customFont: bridge ? bridge.fontFamily : ""
    readonly property string activeMarkdown: bridge ? bridge.activeMarkdown : ""
    readonly property string activeSingleLine: bridge ? bridge.activeSingleLine : ""
    readonly property int slideCount: bridge ? bridge.slideCount : 0
    readonly property int currentIndex: bridge ? bridge.currentIndex : 0

    readonly property color resolvedTextColor: {
        const preset = bridge ? bridge.colorPreset : "theme"
        if (preset === "accent")
            return root.accent
        if (preset === "amber")
            return root.darkMode ? "#FBBF24" : "#B45309"
        if (preset === "green")
            return root.darkMode ? "#34D399" : "#047857"
        if (preset === "rose")
            return root.darkMode ? "#FB7185" : "#BE123C"
        return root.ink
    }

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
    }

    Timer {
        interval: Math.max(3000, root.rotateSec * 1000)
        repeat: true
        running: root.visible && root.rotateSec > 0 && root.slideCount > 1 && !bannerHover.hovered
        onTriggered: {
            if (root.bridge)
                root.bridge.nextSlide()
        }
    }

    Item {
        id: bannerArea
        anchors.fill: parent
        anchors.rightMargin: 24
        clip: true

        HoverHandler {
            id: bannerHover
        }

        Item {
            id: bannerContentBox
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.topMargin: 2
            anchors.bottom: bannerBottom.visible ? bannerBottom.top : parent.bottom
            anchors.bottomMargin: bannerBottom.visible ? 4 : 2

            Rectangle {
                id: quoteBar
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.topMargin: 4
                anchors.bottomMargin: 4
                width: 3
                radius: 2
                color: root.accent
                opacity: 0.8
            }

            // 模式 1：自动换行（高度不足时纵向滑动阅读，不截断）
            Flickable {
                id: wrapFlick
                visible: root.overflowMode !== "scroll"
                anchors.left: quoteBar.right
                anchors.leftMargin: 10
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                clip: true
                contentWidth: width
                contentHeight: Math.max(height, wrapText.implicitHeight)
                flickableDirection: Flickable.VerticalFlick
                boundsBehavior: Flickable.StopAtBounds
                interactive: contentHeight > height + 1

                Text {
                    id: wrapText
                    width: wrapFlick.width
                    y: wrapFlick.contentHeight > wrapFlick.height + 1
                        ? 0
                        : Math.max(0, (wrapFlick.height - implicitHeight) / 2)
                    text: root.activeMarkdown
                    textFormat: Text.MarkdownText
                    wrapMode: Text.Wrap
                    color: root.resolvedTextColor
                    linkColor: root.accent
                    font.pixelSize: root.fontSize
                    font.family: root.customFont !== "" ? root.customFont : undefined
                    font.weight: Font.Medium
                    lineHeight: 1.32
                    onLinkActivated: (link) => {
                        if (root.bridge)
                            root.bridge.openLink(link)
                    }
                }
            }

            // 模式 2：横向滚动（超出宽度时平滑无缝跑马灯，悬停原地暂停）
            Item {
                id: marqueeClip
                visible: root.overflowMode === "scroll"
                anchors.left: quoteBar.right
                anchors.leftMargin: 10
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                clip: true

                readonly property real gap: 52
                readonly property bool shouldScroll: marqueePrimary.implicitWidth > width + 2

                onShouldScrollChanged: {
                    if (!shouldScroll)
                        marqueeTrack.x = 0
                }

                Connections {
                    target: root.bridge
                    ignoreUnknownSignals: true
                    function onSlideChanged() {
                        marqueeTrack.x = 0
                        wrapFlick.contentY = 0
                        if (marqueeAnim.running)
                            marqueeAnim.restart()
                    }
                    function onConfigChanged() {
                        marqueeTrack.x = 0
                        wrapFlick.contentY = 0
                        if (marqueeAnim.running)
                            marqueeAnim.restart()
                    }
                }

                Item {
                    id: marqueeTrack
                    anchors.verticalCenter: parent.verticalCenter
                    height: marqueePrimary.implicitHeight
                    width: marqueePrimary.implicitWidth * 2 + marqueeClip.gap
                    x: 0

                    Text {
                        id: marqueePrimary
                        anchors.verticalCenter: parent.verticalCenter
                        text: root.activeSingleLine
                        textFormat: Text.MarkdownText
                        wrapMode: Text.NoWrap
                        color: root.resolvedTextColor
                        linkColor: root.accent
                        font.pixelSize: root.fontSize
                        font.family: root.customFont !== "" ? root.customFont : undefined
                        font.weight: Font.Medium
                        onLinkActivated: (link) => {
                            if (root.bridge)
                                root.bridge.openLink(link)
                        }
                    }

                    Text {
                        visible: marqueeClip.shouldScroll
                        x: marqueePrimary.implicitWidth + marqueeClip.gap
                        anchors.verticalCenter: parent.verticalCenter
                        text: root.activeSingleLine
                        textFormat: Text.MarkdownText
                        wrapMode: Text.NoWrap
                        color: root.resolvedTextColor
                        linkColor: root.accent
                        font.pixelSize: root.fontSize
                        font.family: root.customFont !== "" ? root.customFont : undefined
                        font.weight: Font.Medium
                        onLinkActivated: (link) => {
                            if (root.bridge)
                                root.bridge.openLink(link)
                        }
                    }

                    SequentialAnimation on x {
                        id: marqueeAnim
                        running: root.visible
                            && root.overflowMode === "scroll"
                            && marqueeClip.shouldScroll
                        paused: bannerHover.hovered
                        loops: Animation.Infinite

                        PauseAnimation { duration: 1100 }
                        NumberAnimation {
                            from: 0
                            to: -(marqueePrimary.implicitWidth + marqueeClip.gap)
                            duration: Math.max(3200, Math.round((marqueePrimary.implicitWidth + marqueeClip.gap) * 22))
                            easing.type: Easing.Linear
                        }
                    }
                }
            }
        }

        Item {
            id: bannerBottom
            visible: bannerArea.height >= 44
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 18

            Row {
                visible: root.slideCount > 1
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                spacing: 5

                Repeater {
                    model: root.slideCount

                    delegate: Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: index === root.currentIndex ? 14 : 5
                        height: 4
                        radius: 2
                        color: index === root.currentIndex ? root.accent : root.inkSoft
                        opacity: index === root.currentIndex ? 0.9 : 0.35

                        Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                    }
                }
            }

            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 5
                opacity: bannerHover.hovered ? 1.0 : 0.45

                Behavior on opacity { NumberAnimation { duration: 150 } }

                Rectangle {
                    height: 18
                    width: modeLabel.implicitWidth + 12
                    radius: 6
                    color: modeMouse.containsMouse ? root.accentSoft : root.surfaceSubtle

                    Behavior on color { ColorAnimation { duration: 120 } }

                    Text {
                        id: modeLabel
                        anchors.centerIn: parent
                        text: root.overflowMode === "scroll"
                            ? root.t("banner.mode.scroll", "Scroll")
                            : root.t("banner.mode.wrap", "Wrap")
                        color: modeMouse.containsMouse ? root.accent : root.inkMuted
                        font.pixelSize: 10
                        font.weight: Font.Medium
                    }

                    MouseArea {
                        id: modeMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: if (root.bridge) root.bridge.toggleOverflowMode()
                    }
                }

                Rectangle {
                    visible: root.slideCount > 1
                    width: 18
                    height: 18
                    radius: 6
                    color: prevMouse.containsMouse ? root.accentSoft : root.surfaceSubtle

                    Behavior on color { ColorAnimation { duration: 120 } }

                    Rin.IconWidget {
                        anchors.centerIn: parent
                        icon: "ic_fluent_chevron_left_20_regular"
                        size: 11
                        color: prevMouse.containsMouse ? root.accent : root.inkMuted
                    }
                    MouseArea {
                        id: prevMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: if (root.bridge) root.bridge.prevSlide()
                    }
                }

                Rectangle {
                    visible: root.slideCount > 1
                    width: 18
                    height: 18
                    radius: 6
                    color: nextMouse.containsMouse ? root.accentSoft : root.surfaceSubtle

                    Behavior on color { ColorAnimation { duration: 120 } }

                    Rin.IconWidget {
                        anchors.centerIn: parent
                        icon: "ic_fluent_chevron_right_20_regular"
                        size: 11
                        color: nextMouse.containsMouse ? root.accent : root.inkMuted
                    }
                    MouseArea {
                        id: nextMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: if (root.bridge) root.bridge.nextSlide()
                    }
                }
            }
        }
    }
}
