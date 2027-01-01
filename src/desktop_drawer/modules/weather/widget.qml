import QtQuick
import RinUI as Rin

// 官方天气模块桌面抽屉内容（自适应字号 + 实时温湿体感 + 拉高自动显示未来 3 日预报）
Item {
    id: root

    property var bridge: null
    property var colors: null

    readonly property color ink: colors ? colors.ink : "#0F172A"
    readonly property color inkMuted: colors ? colors.inkMuted : "#475569"
    readonly property color inkSoft: colors ? colors.inkSoft : "#94A3B8"
    readonly property color divider: colors ? colors.divider : "#180F172A"
    readonly property color accent: bridge ? bridge.weatherAccent : "#F59E0B"

    readonly property bool showDetails: bridge ? bridge.showDetails : true
    readonly property bool showForecast: bridge ? bridge.showForecast : true
    readonly property var forecastList: bridge ? (bridge.forecastDays || []) : []

    Item {
        id: weatherArea
        anchors.fill: parent
        anchors.leftMargin: 18
        anchors.rightMargin: 22
        anchors.topMargin: 10
        anchors.bottomMargin: 12

        readonly property bool expandedForecast: root.showForecast && root.forecastList.length > 0 && height >= 134
        readonly property real heroHeight: expandedForecast ? Math.max(66, height - 68) : height
        readonly property int citySize: Math.max(12, Math.min(20, Math.round(heroHeight * 0.19)))
        readonly property int tempSize: Math.max(20, Math.min(44, Math.round(heroHeight * 0.36)))
        readonly property int condSize: Math.max(13, Math.min(22, Math.round(heroHeight * 0.21)))
        readonly property int detailSize: Math.max(12, Math.min(16, Math.round(heroHeight * 0.155)))
        readonly property int iconSize: Math.max(18, Math.min(36, Math.round(heroHeight * 0.32)))

        HoverHandler {
            id: weatherHover
        }

        Column {
            id: mainCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            spacing: weatherArea.expandedForecast ? 6 : Math.max(3, Math.round(weatherArea.heroHeight * 0.045))

            // 顶部城市名（明亮清晰）
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: root.bridge ? root.bridge.cityName : ""
                color: root.ink
                opacity: 0.94
                font.family: ctrl.effectiveAppFont
                font.pixelSize: weatherArea.citySize
                font.weight: Font.DemiBold
                font.letterSpacing: 0.5
            }

            // 中间：Fluent 天气图标 + 醒目温度 + 天气状况
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: Math.max(6, Math.round(weatherArea.heroHeight * 0.09))

                Rin.IconWidget {
                    anchors.verticalCenter: parent.verticalCenter
                    icon: root.bridge ? root.bridge.weatherIcon : "ic_fluent_weather_cloudy_20_regular"
                    size: weatherArea.iconSize
                    color: root.accent
                }

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.bridge ? root.bridge.temperatureText : "--°"
                    color: root.ink
                    font.family: ctrl.effectiveAppFont
                    font.pixelSize: weatherArea.tempSize
                    font.bold: true
                    lineHeight: 0.96
                }

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.bridge ? root.bridge.conditionText : ""
                    color: root.ink
                    opacity: 0.88
                    font.family: ctrl.effectiveAppFont
                    font.pixelSize: weatherArea.condSize
                    font.weight: Font.Medium
                }
            }

            // 底部高低温 / 体感 / 湿度行（强化字号与对比度）
            Text {
                visible: root.showDetails && text !== "" && weatherArea.height >= 76
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: 11
                text: root.bridge
                    ? (weatherArea.height >= 106 ? root.bridge.detailLine : root.bridge.compactRangeLine)
                    : ""
                color: root.ink
                opacity: 0.88
                font.family: ctrl.effectiveAppFont
                font.pixelSize: weatherArea.detailSize
                font.weight: Font.Medium
            }

            // 拉高抽屉后自动显示未来 3 日预报
            Rectangle {
                visible: weatherArea.expandedForecast
                width: parent.width
                height: 1
                color: root.divider
            }

            Row {
                visible: weatherArea.expandedForecast
                width: parent.width
                spacing: 4

                Repeater {
                    model: root.forecastList

                    delegate: Column {
                        width: Math.floor((mainCol.width - 8) / Math.max(1, root.forecastList.length))
                        spacing: 3

                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: modelData.label
                            color: root.ink
                            opacity: 0.84
                            font.family: ctrl.effectiveAppFont
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }

                        Rin.IconWidget {
                            anchors.horizontalCenter: parent.horizontalCenter
                            icon: modelData.icon
                            size: 17
                            color: modelData.accent
                        }

                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: modelData.range
                            color: root.ink
                            opacity: 0.94
                            font.family: ctrl.effectiveAppFont
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }
                    }
                }
            }
        }

        // 右下角悬停轻巧刷新钮
        Rectangle {
            visible: weatherHover.hovered || (root.bridge && root.bridge.loading)
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            width: 22
            height: 22
            radius: 11
            color: refreshMouse.containsMouse
                ? (root.colors ? root.colors.accentSoft : "#1C2563EB")
                : "transparent"

            Rin.IconWidget {
                anchors.centerIn: parent
                icon: "ic_fluent_arrow_sync_20_regular"
                size: 12
                color: root.inkMuted
            }

            MouseArea {
                id: refreshMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: if (root.bridge) root.bridge.refreshNow()
            }
        }
    }
}
