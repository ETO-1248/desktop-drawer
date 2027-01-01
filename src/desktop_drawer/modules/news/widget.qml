import QtQuick
import RinUI as Rin

// 官方资讯/公告模块卡片视图（按级别色标显示，多页时支持轮换与轻巧翻页）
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
    readonly property color okBg: colors ? colors.okBg : "#1A10B981"
    readonly property color okInk: colors ? colors.okInk : "#059669"
    readonly property color warnBg: colors ? colors.warnBg : "#20F59E0B"
    readonly property color warnInk: colors ? colors.warnInk : "#B45309"
    readonly property color dangerBg: colors ? colors.dangerBg : "#18EF4444"
    readonly property color dangerInk: colors ? colors.dangerInk : "#DC2626"

    readonly property var newsList: bridge ? bridge.visibleItems : []
    readonly property int pageCount: bridge ? bridge.pageCount : 1
    readonly property int pageIndex: bridge ? bridge.pageIndex : 0

    function tagBgFor(level) {
        if (level === "success") return root.okBg
        if (level === "warning") return root.warnBg
        if (level === "urgent") return root.dangerBg
        return root.accentSoft
    }

    function tagInkFor(level) {
        if (level === "success") return root.okInk
        if (level === "warning") return root.warnInk
        if (level === "urgent") return root.dangerInk
        return root.accent
    }

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
    }

    Item {
        id: newsArea
        anchors.fill: parent
        anchors.rightMargin: 24
        clip: true

        HoverHandler {
            id: newsHover
        }

        Text {
            visible: root.newsList.length === 0
            anchors.centerIn: parent
            text: root.t("news.empty", "No announcements")
            color: root.inkSoft
            font.family: ctrl.effectiveAppFont
            font.pixelSize: 12
        }

        Flickable {
            id: newsFlick
            visible: root.newsList.length > 0
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: pagerRow.visible ? pagerRow.top : parent.bottom
            anchors.bottomMargin: pagerRow.visible ? 4 : 0
            clip: true
            contentWidth: width
            contentHeight: Math.max(height, newsColumn.implicitHeight)
            flickableDirection: Flickable.VerticalFlick
            boundsBehavior: Flickable.StopAtBounds
            interactive: contentHeight > height + 1

            Column {
                id: newsColumn
                width: newsFlick.width
                y: newsFlick.contentHeight > newsFlick.height + 1
                    ? 0
                    : Math.max(0, (newsFlick.height - implicitHeight) / 2)
                spacing: 8

                Repeater {
                    model: root.newsList

                    delegate: Item {
                        width: newsColumn.width
                        height: Math.max(20, newsText.implicitHeight)

                        Rectangle {
                            id: newsTagBox
                            anchors.left: parent.left
                            anchors.top: parent.top
                            anchors.topMargin: 1
                            width: Math.max(38, newsTagText.implicitWidth + 12)
                            height: 19
                            radius: 6
                            color: root.tagBgFor(modelData.level)

                            Text {
                                id: newsTagText
                                anchors.centerIn: parent
                                text: modelData.tag
                                color: root.tagInkFor(modelData.level)
                                font.family: ctrl.effectiveAppFont
                                font.pixelSize: 10
                                font.weight: Font.DemiBold
                            }
                        }

                        Text {
                            id: newsText
                            anchors.left: newsTagBox.right
                            anchors.leftMargin: 8
                            anchors.right: parent.right
                            anchors.top: parent.top
                            wrapMode: Text.Wrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                            text: modelData.text
                            color: root.ink
                            font.family: ctrl.effectiveAppFont
                            font.pixelSize: 12
                            lineHeight: 1.32
                        }
                    }
                }
            }
        }

        // 多页时底部轻巧翻页与页码
        Item {
            id: pagerRow
            visible: root.pageCount > 1 && newsArea.height >= 48
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 18

            Text {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                text: (root.pageIndex + 1) + " / " + root.pageCount
                color: root.inkSoft
                font.family: ctrl.effectiveAppFont
                font.pixelSize: 10
            }

            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4
                opacity: newsHover.hovered ? 1.0 : 0.4

                Behavior on opacity { NumberAnimation { duration: 140 } }

                Rectangle {
                    width: 18
                    height: 18
                    radius: 6
                    color: prevMouse.containsMouse ? root.accentSoft : root.surfaceSubtle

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
                        onClicked: if (root.bridge) root.bridge.prevPage()
                    }
                }

                Rectangle {
                    width: 18
                    height: 18
                    radius: 6
                    color: nextMouse.containsMouse ? root.accentSoft : root.surfaceSubtle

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
                        onClicked: if (root.bridge) root.bridge.nextPage()
                    }
                }
            }
        }
    }
}
