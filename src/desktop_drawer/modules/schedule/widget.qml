import QtQuick

// 官方日程 / 课表模块桌面抽屉内容（原生兼容 ClassIsland / CSES 课表，带实时进度与倒计时胶囊）
Item {
    id: root

    property var bridge: null
    property var colors: null

    readonly property color ink: colors ? colors.ink : "#0F172A"
    readonly property color inkMuted: colors ? colors.inkMuted : "#475569"
    readonly property color inkSoft: colors ? colors.inkSoft : "#94A3B8"
    readonly property color accent: colors ? colors.accent : "#2563EB"
    readonly property color accentSoft: colors ? colors.accentSoft : "#1C2563EB"
    readonly property color surfaceSubtle: colors ? colors.surfaceSubtle : "#0D0F172A"
    readonly property color okBg: colors ? colors.okBg : "#1A16A34A"
    readonly property color okInk: colors ? colors.okInk : "#15803D"

    readonly property var entryList: bridge ? (bridge.todayEntries || []) : []
    readonly property int activeIndex: bridge ? bridge.activeIndex : 0
    readonly property bool allDone: bridge ? bridge.allDone : false
    readonly property string headerText: bridge ? bridge.headerText : ""

    function t(key, fallback) {
        if (bridge && bridge.strings && bridge.strings[key])
            return bridge.strings[key]
        return fallback || ""
    }

    function scrollToActive() {
        if (entryList.length === 0 || schedFlick.contentHeight <= schedFlick.height + 1) {
            schedFlick.contentY = 0
            return
        }
        const rowH = 30
        const targetY = Math.max(0, activeIndex * rowH - rowH * 0.5)
        const maxY = Math.max(0, schedFlick.contentHeight - schedFlick.height)
        schedFlick.contentY = Math.min(targetY, maxY)
    }

    onActiveIndexChanged: Qt.callLater(scrollToActive)
    onHeightChanged: Qt.callLater(scrollToActive)

    Item {
        id: schedArea
        anchors.fill: parent
        anchors.leftMargin: 16
        anchors.rightMargin: 24
        anchors.topMargin: 10
        anchors.bottomMargin: 12

        // 顶部轻巧课表信息行（空间足够时显示）
        Text {
            id: headerLabel
            visible: schedArea.height >= 86 && root.headerText !== ""
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            text: root.headerText
            color: root.inkSoft
            elide: Text.ElideRight
            font.family: ctrl.effectiveAppFont
            font.pixelSize: 10
            font.weight: Font.Medium
        }

        // 空状态 / 今日课程已全部结束
        Text {
            visible: root.entryList.length === 0
            anchors.centerIn: parent
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: root.allDone
                ? root.t("schedule.allDone", "All classes finished today")
                : root.t("schedule.empty", "No classes scheduled today")
            color: root.inkSoft
            font.family: ctrl.effectiveAppFont
            font.pixelSize: 12
        }

        Flickable {
            id: schedFlick
            visible: root.entryList.length > 0
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: headerLabel.visible ? headerLabel.bottom : parent.top
            anchors.topMargin: headerLabel.visible ? 6 : 0
            anchors.bottom: parent.bottom
            clip: true
            contentWidth: width
            contentHeight: Math.max(height, schedColumn.implicitHeight)
            flickableDirection: Flickable.VerticalFlick
            boundsBehavior: Flickable.StopAtBounds
            interactive: contentHeight > height + 1

            Column {
                id: schedColumn
                width: schedFlick.width
                y: schedFlick.contentHeight > schedFlick.height + 1
                    ? 0
                    : Math.max(0, (schedFlick.height - implicitHeight) / 2)
                spacing: 6

                Repeater {
                    model: root.entryList

                    delegate: Item {
                        readonly property bool isCurrent: modelData.status === "current"
                        readonly property bool isNext: modelData.status === "next"
                        readonly property bool isDone: modelData.status === "done"

                        width: schedColumn.width
                        height: isCurrent ? 28 : 23
                        opacity: isDone ? 0.48 : 1.0

                        // 正在进行的课程底纹进度条
                        Rectangle {
                            visible: isCurrent
                            anchors.fill: parent
                            radius: 7
                            color: root.surfaceSubtle
                            clip: true

                            Rectangle {
                                anchors.left: parent.left
                                anchors.top: parent.top
                                anchors.bottom: parent.bottom
                                width: Math.max(6, Math.round(parent.width * Math.max(0, Math.min(1, modelData.progress))))
                                color: root.accentSoft
                                Behavior on width { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
                            }
                        }

                        // 左侧时间胶囊
                        Rectangle {
                            id: timeChip
                            anchors.left: parent.left
                            anchors.leftMargin: isCurrent ? 3 : 0
                            anchors.verticalCenter: parent.verticalCenter
                            width: 44
                            height: 20
                            radius: 6
                            color: isCurrent ? root.accent : (isNext ? root.accentSoft : root.surfaceSubtle)

                            Text {
                                anchors.centerIn: parent
                                text: modelData.start
                                color: isCurrent ? "#FFFFFF" : (isNext ? root.accent : root.inkMuted)
                                font.family: ctrl.effectiveAppFont
                                font.pixelSize: 10
                                font.weight: Font.DemiBold
                            }
                        }

                        // 右侧倒计时 / 进行中胶囊
                        Rectangle {
                            id: statusBadge
                            visible: modelData.badge !== ""
                            anchors.right: parent.right
                            anchors.rightMargin: isCurrent ? 4 : 0
                            anchors.verticalCenter: parent.verticalCenter
                            width: badgeText.implicitWidth + 12
                            height: 18
                            radius: 9
                            color: isCurrent ? root.accentSoft : root.okBg

                            Text {
                                id: badgeText
                                anchors.centerIn: parent
                                text: modelData.badge
                                color: isCurrent ? root.accent : root.okInk
                                font.family: ctrl.effectiveAppFont
                                font.pixelSize: 10
                                font.weight: Font.Medium
                            }
                        }

                        // 中间课程名（及可选教师/地点）
                        Text {
                            anchors.left: timeChip.right
                            anchors.leftMargin: 8
                            anchors.right: statusBadge.visible ? statusBadge.left : parent.right
                            anchors.rightMargin: statusBadge.visible ? 6 : 4
                            anchors.verticalCenter: parent.verticalCenter
                            elide: Text.ElideRight
                            text: modelData.teacher !== ""
                                ? (modelData.subject + " · " + modelData.teacher)
                                : modelData.subject
                            color: (isCurrent || isNext) ? root.ink : root.inkMuted
                            font.family: ctrl.effectiveAppFont
                            font.pixelSize: isCurrent ? 13 : 12
                            font.weight: isCurrent ? Font.DemiBold : (isNext ? Font.Medium : Font.Normal)
                        }
                    }
                }
            }
        }
    }
}
