import QtQuick

// UI 阶段占位内容：保持与卡片壳体一致的视觉规范，不代表正式模块实现。
Item {
    id: root

    property string cardId: ""
    property var colors
    property var translations: ({})

    readonly property color ink: colors ? colors.ink : "#0F172A"
    readonly property color inkMuted: colors ? colors.inkMuted : "#475569"
    readonly property color inkSoft: colors ? colors.inkSoft : "#94A3B8"
    readonly property color accent: colors ? colors.accent : "#2563EB"
    readonly property color accentSoft: colors ? colors.accentSoft : "#1A2563EB"
    readonly property color surfaceSubtle: colors ? colors.surfaceSubtle : "#F0F4F8FB"
    readonly property color tileBg: colors ? colors.tileBg : "#F21E293B"
    readonly property color tileBgHover: colors ? colors.tileBgHover : "#FF0F172A"
    readonly property color tileBorder: colors ? colors.tileBorder : "#120F172A"
    readonly property color tileInk: colors ? colors.tileInk : "#F8FAFC"
    readonly property color dangerBg: colors ? colors.dangerBg : "#18EF4444"
    readonly property color dangerInk: colors ? colors.dangerInk : "#DC2626"
    readonly property color okBg: colors ? colors.okBg : "#1A10B981"
    readonly property color okInk: colors ? colors.okInk : "#059669"
    readonly property color divider: colors ? colors.divider : "#120F172A"

    property date now: new Date()
    property int bannerIndex: 0

    function t(key) {
        if (root.translations && root.translations[key] !== undefined && root.translations[key] !== null)
            return root.translations[key]
        return key
    }

    readonly property var bannerSlides: [
        t("demo.banner.1"),
        t("demo.banner.2"),
        t("demo.banner.3")
    ]
    readonly property var scheduleItems: [
        { "time": "08:00", "title": t("demo.schedule.1.title") },
        { "time": "10:00", "title": t("demo.schedule.2.title") },
        { "time": "14:30", "title": t("demo.schedule.3.title") }
    ]
    readonly property var newsItems: [
        { "tag": t("demo.news.1.tag"), "text": t("demo.news.1.text") },
        { "tag": t("demo.news.2.tag"), "text": t("demo.news.2.text") }
    ]
    readonly property var launcherLabels: [
        t("demo.launcher.1"), t("demo.launcher.2"), t("demo.launcher.3"), t("demo.launcher.4"),
        t("demo.launcher.5"), t("demo.launcher.6"), t("demo.launcher.7"), t("demo.launcher.8")
    ]
    readonly property var weekNames: [
        t("demo.clock.week.0"), t("demo.clock.week.1"), t("demo.clock.week.2"),
        t("demo.clock.week.3"), t("demo.clock.week.4"), t("demo.clock.week.5"),
        t("demo.clock.week.6")
    ]
    readonly property var monthNames: [
        t("demo.clock.month.0"), t("demo.clock.month.1"), t("demo.clock.month.2"),
        t("demo.clock.month.3"), t("demo.clock.month.4"), t("demo.clock.month.5"),
        t("demo.clock.month.6"), t("demo.clock.month.7"), t("demo.clock.month.8"),
        t("demo.clock.month.9"), t("demo.clock.month.10"), t("demo.clock.month.11")
    ]

    function pad2(value) {
        return value < 10 ? "0" + value : "" + value
    }

    readonly property string clockYearMonth: t("demo.clock.ym")
        .replace("{year}", String(now.getFullYear()))
        .replace("{monthNumber}", String(now.getMonth() + 1))
        .replace("{monthName}", monthNames[now.getMonth()])
    readonly property string clockMain: t("demo.clock.day").replace("{day}", String(now.getDate()))
        + "  " + weekNames[now.getDay()]
    readonly property string clockTime: pad2(now.getHours()) + ":" + pad2(now.getMinutes())

    Timer {
        interval: 1000
        repeat: true
        running: root.cardId === "clock"
        onTriggered: root.now = new Date()
    }

    Timer {
        interval: 5500
        repeat: true
        running: root.cardId === "banner" && !bannerHover.hovered
        onTriggered: root.bannerIndex = (root.bannerIndex + 1) % root.bannerSlides.length
    }

    // ---------- 时间日期（双层层次 + 时间胶囊，随卡片高度自适应居中） ----------
    Item {
        anchors.fill: parent
        anchors.rightMargin: 22
        visible: root.cardId === "clock"

        Column {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2

            Text {
                anchors.right: parent.right
                text: root.clockYearMonth
                color: root.inkSoft
                font.pixelSize: 13
                font.weight: Font.Medium
                font.letterSpacing: 0.6
            }

            Text {
                anchors.right: parent.right
                text: root.clockMain
                color: root.ink
                font.pixelSize: 30
                font.bold: true
            }

            Item {
                anchors.right: parent.right
                width: clockTimePill.width
                height: clockTimePill.height + 2

                Rectangle {
                    id: clockTimePill
                    anchors.bottom: parent.bottom
                    height: 22
                    width: clockTimeText.implicitWidth + 14
                    radius: 11
                    color: root.accentSoft

                    Text {
                        id: clockTimeText
                        anchors.centerIn: parent
                        text: root.clockTime
                        color: root.accent
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        font.family: "Consolas"
                    }
                }
            }
        }
    }

    // ---------- 倒计日（卡片内水平垂直真居中） ----------
    Item {
        anchors.fill: parent
        anchors.leftMargin: 22
        anchors.rightMargin: 22
        visible: root.cardId === "dday"

        Column {
            anchors.centerIn: parent
            spacing: 3

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.t("demo.dday.title")
                color: root.inkMuted
                font.pixelSize: 13
                font.weight: Font.Medium
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.t("demo.dday.value")
                color: root.accent
                font.pixelSize: 28
                font.bold: true
            }
        }
    }

    // ---------- 天气（清爽居中 + 暖色晴天点缀） ----------
    Item {
        anchors.fill: parent
        anchors.leftMargin: 22
        anchors.rightMargin: 22
        visible: root.cardId === "weather"

        Column {
            anchors.centerIn: parent
            spacing: 4

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.t("demo.weather.city")
                color: root.inkMuted
                font.pixelSize: 13
                font.weight: Font.Medium
                font.letterSpacing: 0.5
            }

            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 8

                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 10
                    height: 10
                    radius: 5
                    color: "#F59E0B"
                }

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.t("demo.weather.temperature")
                    color: root.ink
                    font.pixelSize: 24
                    font.bold: true
                }

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.t("demo.weather.condition")
                    color: root.inkMuted
                    font.pixelSize: 15
                    font.weight: Font.Medium
                }
            }
        }
    }

    // ---------- 日程 / 课表（动态锚定，不与状态胶囊重叠） ----------
    Item {
        anchors.fill: parent
        anchors.rightMargin: 24
        visible: root.cardId === "schedule"

        Column {
            id: scheduleColumn
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width
            spacing: 7

            Repeater {
                model: root.scheduleItems

                delegate: Item {
                    width: scheduleColumn.width
                    height: 22

                    Rectangle {
                        id: timeChip
                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter
                        width: 46
                        height: 21
                        radius: 6
                        color: index === 0 ? root.accentSoft : root.surfaceSubtle

                        Text {
                            anchors.centerIn: parent
                            text: modelData.time
                            color: index === 0 ? root.accent : root.inkMuted
                            font.pixelSize: 11
                            font.family: "Consolas"
                            font.weight: Font.DemiBold
                        }
                    }

                    Rectangle {
                        id: scheduleBadgeBox
                        visible: index === 2
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        width: scheduleBadge.implicitWidth + 12
                        height: 19
                        radius: 9
                        color: root.okBg

                        Text {
                            id: scheduleBadge
                            anchors.centerIn: parent
                            text: root.t("demo.schedule.badge")
                            color: root.okInk
                            font.pixelSize: 10
                            font.weight: Font.Medium
                        }
                    }

                    Text {
                        anchors.left: timeChip.right
                        anchors.leftMargin: 8
                        anchors.right: scheduleBadgeBox.visible ? scheduleBadgeBox.left : parent.right
                        anchors.rightMargin: scheduleBadgeBox.visible ? 8 : 0
                        anchors.verticalCenter: parent.verticalCenter
                        elide: Text.ElideRight
                        text: modelData.title
                        color: index === 0 ? root.ink : root.inkMuted
                        font.pixelSize: 12
                        font.weight: index === 0 ? Font.Medium : Font.Normal
                    }
                }
            }
        }
    }

    // ---------- 文字 / 标语（左侧强调竖条 + 悬停暂停 + 分页点） ----------
    Item {
        id: bannerArea
        anchors.fill: parent
        anchors.rightMargin: 24
        visible: root.cardId === "banner"

        HoverHandler {
            id: bannerHover
            enabled: root.cardId === "banner"
        }

        Item {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.topMargin: 2
            anchors.bottom: bannerBottom.top
            anchors.bottomMargin: 4

            Rectangle {
                id: quoteBar
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.topMargin: 2
                anchors.bottomMargin: 2
                width: 3
                radius: 2
                color: root.accent
                opacity: 0.75
            }

            Text {
                anchors.left: quoteBar.right
                anchors.leftMargin: 10
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                text: root.bannerSlides[root.bannerIndex]
                textFormat: Text.RichText
                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
                color: root.ink
                font.pixelSize: 12
                lineHeight: 1.4
            }
        }

        Item {
            id: bannerBottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 20

            Row {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                spacing: 5

                Repeater {
                    model: root.bannerSlides.length

                    delegate: Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: index === root.bannerIndex ? 14 : 5
                        height: 5
                        radius: 3
                        color: index === root.bannerIndex ? root.accent : root.inkSoft
                        opacity: index === root.bannerIndex ? 0.95 : 0.4

                        Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                    }
                }
            }

            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 5

                Rectangle {
                    width: 20
                    height: 20
                    radius: 6
                    color: prevMouse.containsMouse ? root.accentSoft : root.surfaceSubtle

                    Behavior on color { ColorAnimation { duration: 120 } }

                    Text {
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: -1
                        text: "‹"
                        color: prevMouse.containsMouse ? root.accent : root.inkMuted
                        font.pixelSize: 13
                        font.bold: true
                    }
                    MouseArea {
                        id: prevMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.bannerIndex = (root.bannerIndex + root.bannerSlides.length - 1) % root.bannerSlides.length
                    }
                }

                Rectangle {
                    width: 20
                    height: 20
                    radius: 6
                    color: nextMouse.containsMouse ? root.accentSoft : root.surfaceSubtle

                    Behavior on color { ColorAnimation { duration: 120 } }

                    Text {
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: -1
                        text: "›"
                        color: nextMouse.containsMouse ? root.accent : root.inkMuted
                        font.pixelSize: 13
                        font.bold: true
                    }
                    MouseArea {
                        id: nextMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.bannerIndex = (root.bannerIndex + 1) % root.bannerSlides.length
                    }
                }
            }
        }
    }

    // ---------- 资讯 / 公告（标签宽度自适应，兼顾中英文） ----------
    Item {
        anchors.fill: parent
        anchors.rightMargin: 24
        visible: root.cardId === "news"

        Column {
            id: newsColumn
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width
            spacing: 8

            Repeater {
                model: root.newsItems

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
                        color: root.accentSoft

                        Text {
                            id: newsTagText
                            anchors.centerIn: parent
                            text: modelData.tag
                            color: root.accent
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
                        font.pixelSize: 12
                        lineHeight: 1.3
                    }
                }
            }
        }
    }

    // ---------- 启动器（4×2 居中自适应方块磁贴，避让右上角 > 按钮） ----------
    Item {
        id: launcherWrap
        anchors.fill: parent
        anchors.topMargin: 24
        anchors.leftMargin: 2
        anchors.rightMargin: 2
        visible: root.cardId === "launcher"

        readonly property int gap: 8
        readonly property real tileSize: Math.max(
            40,
            Math.min(
                (width - gap * 3) / 4,
                (height - gap) / 2
            )
        )

        Grid {
            id: launcherGrid
            anchors.centerIn: parent
            columns: 4
            spacing: launcherWrap.gap

            Repeater {
                model: root.launcherLabels

                delegate: Rectangle {
                    readonly property bool broken: index === 7

                    width: launcherWrap.tileSize
                    height: launcherWrap.tileSize
                    radius: 12
                    color: broken
                        ? root.dangerBg
                        : (tileMouse.containsMouse ? root.tileBgHover : root.tileBg)
                    border.width: 1
                    border.color: broken ? root.dangerInk : root.tileBorder
                    scale: tileMouse.pressed ? 0.94 : (tileMouse.containsMouse ? 1.03 : 1.0)

                    Behavior on color { ColorAnimation { duration: 120 } }
                    Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

                    Text {
                        anchors.centerIn: parent
                        width: parent.width - 10
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                        text: modelData
                        color: broken ? root.dangerInk : root.tileInk
                        font.pixelSize: 10
                        font.weight: Font.Medium
                        lineHeight: 1.18
                    }

                    MouseArea {
                        id: tileMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                    }
                }
            }
        }
    }
}
