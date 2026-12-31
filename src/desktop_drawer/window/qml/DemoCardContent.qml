import QtQuick

// UI 阶段占位内容：只负责还原原型中的卡片视觉，不代表正式模块实现。
Item {
    id: root

    property string cardId: ""
    property var colors
    property var translations: ({})

    readonly property color ink: colors ? colors.ink : "#0F172A"
    readonly property color inkMuted: colors ? colors.inkMuted : "#64748B"
    readonly property color inkSoft: colors ? colors.inkSoft : "#94A3B8"
    readonly property color accent: colors ? colors.accent : "#2563EB"
    readonly property color accentSoft: colors ? colors.accentSoft : "#1F2563EB"
    readonly property color surfaceSubtle: colors ? colors.surfaceSubtle : "#EBF1F5F9"
    readonly property color tileBg: colors ? colors.tileBg : "#111827"
    readonly property color tileInk: colors ? colors.tileInk : "#F8FAFC"
    readonly property color dangerBg: colors ? colors.dangerBg : "#1FEF4444"
    readonly property color dangerInk: colors ? colors.dangerInk : "#DC2626"
    readonly property color okBg: colors ? colors.okBg : "#1F10B981"
    readonly property color okInk: colors ? colors.okInk : "#059669"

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
        running: root.cardId === "banner"
        onTriggered: root.bannerIndex = (root.bannerIndex + 1) % root.bannerSlides.length
    }

    // ---------- 时间日期 ----------
    Item {
        anchors.fill: parent
        visible: root.cardId === "clock"

        Text {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -26
            text: root.clockYearMonth
            color: root.inkSoft
            font.pixelSize: 13
            font.weight: Font.Medium
        }
        Text {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: 2
            text: root.clockMain
            color: root.ink
            font.pixelSize: 28
            font.bold: true
        }
        Text {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: 30
            text: root.clockTime
            color: root.accent
            font.pixelSize: 14
            font.weight: Font.DemiBold
            font.family: "Consolas"
        }
    }

    // ---------- 倒计日 ----------
    Item {
        anchors.fill: parent
        visible: root.cardId === "dday"

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -16
            text: root.t("demo.dday.title")
            color: root.ink
            font.pixelSize: 14
            font.weight: Font.Medium
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: 14
            text: root.t("demo.dday.value")
            color: root.accent
            font.pixelSize: 28
            font.bold: true
        }
    }

    // ---------- 天气 ----------
    Item {
        anchors.fill: parent
        visible: root.cardId === "weather"

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -18
            text: root.t("demo.weather.city")
            color: root.inkMuted
            font.pixelSize: 14
            font.weight: Font.Medium
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: 8
            spacing: 8

            Text {
                height: 32
                verticalAlignment: Text.AlignVCenter
                text: root.t("demo.weather.temperature")
                color: root.ink
                font.pixelSize: 22
                font.bold: true
            }
            Text {
                height: 32
                verticalAlignment: Text.AlignVCenter
                text: root.t("demo.weather.condition")
                color: root.ink
                font.pixelSize: 16
                font.weight: Font.Medium
            }
        }
    }

    // ---------- 日程 / 课表 ----------
    Item {
        anchors.fill: parent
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
                    height: 20

                    Row {
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 8

                        Rectangle {
                            width: 44
                            height: 20
                            radius: 5
                            color: index === 0 ? root.accentSoft : root.surfaceSubtle

                            Text {
                                anchors.centerIn: parent
                                text: modelData.time
                                color: index === 0 ? root.accent : root.inkMuted
                                font.pixelSize: 10
                                font.family: "Consolas"
                                font.weight: Font.DemiBold
                            }
                        }
                        Text {
                            width: 170
                            height: 20
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                            text: modelData.title
                            color: root.ink
                            font.pixelSize: 11
                        }
                    }

                    Rectangle {
                        visible: index === 2
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        width: scheduleBadge.implicitWidth + 12
                        height: 18
                        radius: 9
                        color: root.okBg

                        Text {
                            id: scheduleBadge
                            anchors.centerIn: parent
                            text: root.t("demo.schedule.badge")
                            color: root.okInk
                            font.pixelSize: 10
                        }
                    }
                }
            }
        }
    }

    // ---------- 文字 / 标语 ----------
    Item {
        anchors.fill: parent
        visible: root.cardId === "banner"

        Text {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.topMargin: 4
            anchors.bottom: bannerBottom.top
            anchors.bottomMargin: 4
            text: root.bannerSlides[root.bannerIndex]
            textFormat: Text.RichText
            wrapMode: Text.Wrap
            elide: Text.ElideRight
            color: root.ink
            font.pixelSize: 12
            lineHeight: 1.35
        }

        Item {
            id: bannerBottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 20

            Text {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                text: (root.bannerIndex + 1) + " / " + root.bannerSlides.length
                color: root.inkSoft
                font.pixelSize: 10
            }

            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 6

                Rectangle {
                    width: 20
                    height: 20
                    radius: 6
                    color: root.surfaceSubtle

                    Text {
                        anchors.centerIn: parent
                        text: "‹"
                        color: root.inkMuted
                        font.pixelSize: 13
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.bannerIndex = (root.bannerIndex + root.bannerSlides.length - 1) % root.bannerSlides.length
                    }
                }
                Rectangle {
                    width: 20
                    height: 20
                    radius: 6
                    color: root.surfaceSubtle

                    Text {
                        anchors.centerIn: parent
                        text: "›"
                        color: root.inkMuted
                        font.pixelSize: 13
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.bannerIndex = (root.bannerIndex + 1) % root.bannerSlides.length
                    }
                }
            }
        }
    }

    // ---------- 资讯 / 公告 ----------
    Item {
        anchors.fill: parent
        visible: root.cardId === "news"

        Column {
            id: newsColumn
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width
            spacing: 7

            Repeater {
                model: root.newsItems

                delegate: Row {
                    width: newsColumn.width
                    spacing: 8

                    Rectangle {
                        width: 40
                        height: 18
                        radius: 4
                        color: root.accentSoft

                        Text {
                            anchors.centerIn: parent
                            text: modelData.tag
                            color: root.accent
                            font.pixelSize: 10
                            font.weight: Font.Medium
                        }
                    }
                    Text {
                        width: newsColumn.width - 48
                        wrapMode: Text.Wrap
                        text: modelData.text
                        color: root.ink
                        font.pixelSize: 11
                        lineHeight: 1.25
                    }
                }
            }
        }
    }

    // ---------- 启动器（4×2 磁贴） ----------
    Item {
        anchors.fill: parent
        visible: root.cardId === "launcher"

        Grid {
            id: launcherGrid
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width
            columns: 4
            spacing: 8

            Repeater {
                model: root.launcherLabels

                delegate: Rectangle {
                    readonly property bool broken: index === 7

                    width: (launcherGrid.width - launcherGrid.spacing * 3) / 4
                    height: width
                    radius: 8
                    color: broken ? root.dangerBg : root.tileBg
                    border.width: broken ? 1 : 0
                    border.color: broken ? root.dangerInk : "transparent"

                    Text {
                        anchors.centerIn: parent
                        width: parent.width - 8
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                        text: modelData
                        color: broken ? root.dangerInk : root.tileInk
                        font.pixelSize: 10
                        font.weight: Font.Medium
                    }
                }
            }
        }
    }
}
