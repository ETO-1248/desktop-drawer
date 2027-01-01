import QtQuick

// 官方日程 / 课表模块桌面抽屉内容（原生兼容 ClassIsland / CSES 课表，课程名高对比强调 + 实时进度与倒计时胶囊）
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
    readonly property int maxVisibleLimit: bridge ? bridge.maxVisible : 0
    readonly property bool allDone: bridge ? bridge.allDone : false
    readonly property string headerText: bridge ? bridge.headerText : ""

    function t(key, fallback) {
        if (bridge && bridge.strings && bridge.strings[key])
            return bridge.strings[key]
        return fallback || ""
    }

    function computeVisibleEntries(list, limit) {
        if (!list || list.length === 0)
            return []
        if (limit <= 0 || list.length <= limit)
            return list
        let activeIdx = -1
        for (let i = 0; i < list.length; ++i) {
            const st = list[i].status
            if (st === "current" || st === "next") {
                activeIdx = i
                break
            }
        }
        if (activeIdx < 0) {
            for (let i = 0; i < list.length; ++i) {
                if (list[i].status === "allday") {
                    activeIdx = i
                    break
                }
            }
        }
        if (activeIdx >= 0) {
            const start = Math.min(activeIdx, list.length - limit)
            return list.slice(start, start + limit)
        }
        return list.slice(list.length - limit)
    }

    function scrollToActive() {
        if (schedArea.visibleEntries.length === 0 || schedFlick.contentHeight <= schedFlick.height + 1) {
            schedFlick.contentY = 0
            return
        }
        const rowStride = schedArea.baseRowHeight + schedColumn.spacing
        const targetY = Math.max(0, activeIndex * rowStride - rowStride * 0.45)
        const maxY = Math.max(0, schedFlick.contentHeight - schedFlick.height)
        schedFlick.contentY = Math.min(targetY, maxY)
    }

    onActiveIndexChanged: Qt.callLater(scrollToActive)
    onHeightChanged: Qt.callLater(scrollToActive)

    Item {
        id: schedArea
        anchors.fill: parent
        anchors.leftMargin: 0
        anchors.rightMargin: 20
        anchors.topMargin: 0
        anchors.bottomMargin: 0

        readonly property int subjectSize: 14
        readonly property int currentSubjectSize: 16
        readonly property int baseRowHeight: 23
        readonly property int currentRowHeight: 27
        readonly property int rowSpacing: 3

        readonly property bool hasCurrentEntry: {
            const list = root.entryList
            for (let i = 0; i < list.length; ++i) {
                if (list[i].status === "current")
                    return true
            }
            return false
        }

        // 根据抽屉可用高度动态计算可完整显示的日程条数（无半行裁切）
        readonly property int dynamicFitCount: {
            const avail = Math.max(0, schedFlick.height)
            if (avail <= 0)
                return 1
            const extra = hasCurrentEntry ? Math.max(0, currentRowHeight - baseRowHeight) : 0
            return Math.max(1, Math.floor((avail - extra + rowSpacing) / (baseRowHeight + rowSpacing)))
        }

        readonly property var visibleEntries: root.maxVisibleLimit > 0
            ? root.entryList
            : root.computeVisibleEntries(root.entryList, dynamicFitCount)

        // 顶部课表信息行（空间足够时显示，靠最左对齐）
        Text {
            id: headerLabel
            visible: schedArea.height >= 88 && root.headerText !== ""
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            text: root.headerText
            color: root.ink
            opacity: 0.78
            elide: Text.ElideRight
            font.family: ctrl.effectiveAppFont
            font.pixelSize: 11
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
            color: root.ink
            opacity: 0.82
            font.family: ctrl.effectiveAppFont
            font.pixelSize: 14
            font.weight: Font.Medium
        }

        Flickable {
            id: schedFlick
            visible: root.entryList.length > 0
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: headerLabel.visible ? headerLabel.bottom : parent.top
            anchors.topMargin: headerLabel.visible ? 4 : 0
            anchors.bottom: parent.bottom
            clip: true
            contentWidth: width
            contentHeight: Math.max(height, schedColumn.implicitHeight)
            flickableDirection: Flickable.VerticalFlick
            boundsBehavior: Flickable.StopAtBounds
            interactive: contentHeight > height + 1

            Column {
                id: schedColumn
                x: 0
                width: schedFlick.width
                y: schedFlick.contentHeight > schedFlick.height + 1
                    ? 0
                    : Math.max(0, (schedFlick.height - implicitHeight) / 2)
                spacing: schedArea.rowSpacing

                Repeater {
                    model: schedArea.visibleEntries

                    delegate: Item {
                        readonly property bool isCurrent: modelData.status === "current"
                        readonly property bool isNext: modelData.status === "next"
                        readonly property bool isDone: modelData.status === "done"
                        readonly property bool isAllDay: Boolean(modelData.isAllDay)

                        width: schedColumn.width
                        height: isCurrent ? schedArea.currentRowHeight : schedArea.baseRowHeight
                        opacity: isDone ? 0.62 : 1.0

                        // 正在进行的课程底纹进度条 + 左侧强调竖条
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
                                width: Math.max(8, Math.round(parent.width * Math.max(0, Math.min(1, modelData.progress))))
                                color: root.accent
                                opacity: 0.22
                                Behavior on width { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
                            }

                            Rectangle {
                                anchors.left: parent.left
                                anchors.top: parent.top
                                anchors.bottom: parent.bottom
                                anchors.topMargin: 4
                                anchors.bottomMargin: 4
                                width: 3
                                radius: 2
                                color: root.accent
                            }
                        }

                        // 左侧紧凑时间 / 全天胶囊（贴最左侧）
                        Rectangle {
                            id: timeChip
                            anchors.left: parent.left
                            anchors.leftMargin: isCurrent ? 5 : 0
                            anchors.verticalCenter: parent.verticalCenter
                            width: 42
                            height: isCurrent ? 20 : 18
                            radius: 5
                            color: isCurrent
                                ? root.accent
                                : (isAllDay ? root.okBg : (isNext ? root.accentSoft : root.surfaceSubtle))

                            Text {
                                anchors.centerIn: parent
                                text: modelData.start
                                color: isCurrent
                                    ? "#FFFFFF"
                                    : (isAllDay ? root.okInk : (isNext ? root.accent : root.ink))
                                opacity: (isCurrent || isNext || isAllDay) ? 1.0 : 0.85
                                font.family: ctrl.effectiveAppFont
                                font.pixelSize: 10
                                font.weight: Font.DemiBold
                            }
                        }

                        // 右侧紧凑倒计时 / 进行中胶囊
                        Rectangle {
                            id: statusBadge
                            visible: modelData.badge !== ""
                            anchors.right: parent.right
                            anchors.rightMargin: isCurrent ? 5 : 0
                            anchors.verticalCenter: parent.verticalCenter
                            width: badgeText.implicitWidth + 10
                            height: isCurrent ? 19 : 17
                            radius: 8
                            color: isCurrent ? root.accentSoft : root.okBg

                            Text {
                                id: badgeText
                                anchors.centerIn: parent
                                text: modelData.badge
                                color: isCurrent ? root.accent : root.okInk
                                font.family: ctrl.effectiveAppFont
                                font.pixelSize: 10
                                font.weight: Font.DemiBold
                            }
                        }

                        // 中间：加粗高对比课程名称 + 次级弱化教师/地点信息
                        Row {
                            anchors.left: timeChip.right
                            anchors.leftMargin: 7
                            anchors.right: statusBadge.visible ? statusBadge.left : parent.right
                            anchors.rightMargin: statusBadge.visible ? 6 : 4
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 5
                            clip: true

                            Text {
                                id: subjectText
                                anchors.verticalCenter: parent.verticalCenter
                                width: Math.min(implicitWidth, parent.width)
                                elide: Text.ElideRight
                                text: modelData.subject
                                color: root.ink
                                opacity: isCurrent ? 1.0 : (isNext ? 0.96 : 0.90)
                                font.family: ctrl.effectiveAppFont
                                font.pixelSize: isCurrent
                                    ? schedArea.currentSubjectSize
                                    : (isNext ? schedArea.subjectSize + 1 : schedArea.subjectSize)
                                font.weight: isCurrent ? Font.Bold : Font.DemiBold
                            }

                            Text {
                                visible: modelData.teacher !== "" && (parent.width - subjectText.width - parent.spacing) > 24
                                anchors.verticalCenter: parent.verticalCenter
                                width: Math.max(0, parent.width - subjectText.width - parent.spacing)
                                elide: Text.ElideRight
                                text: "· " + modelData.teacher
                                color: root.ink
                                opacity: 0.65
                                font.family: ctrl.effectiveAppFont
                                font.pixelSize: Math.max(11, schedArea.subjectSize - 2)
                                font.weight: Font.Normal
                            }
                        }
                    }
                }
            }
        }
    }
}
