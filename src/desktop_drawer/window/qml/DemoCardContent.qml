import QtQuick
import RinUI as Rin

// UI 阶段占位内容：保持与卡片壳体一致的视觉规范，不代表正式模块实现。
Item {
    id: root

    property string cardId: ""
    property var colors
    property var translations: ({})
    property string bannerOverflowMode: "wrap"

    signal bannerOverflowModeToggleRequested()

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
    readonly property string activeBannerMarkdown: root.bannerSlides[root.bannerIndex] || ""
    readonly property string activeBannerSingleLine: activeBannerMarkdown.replace(/\s*\n+\s*/g, "   ")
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

    // 2020-2040 农历查表（基准日：2020-01-25 为农历正月初一）
    readonly property var lunarTable: [
        0x07954, 0x06aa0, 0x0ad50, 0x05b52, 0x04b60,
        0x0a6e6, 0x0a4e0, 0x0d260, 0x0ea65, 0x0d530,
        0x05aa0, 0x076a3, 0x096d0, 0x04afb, 0x04ad0,
        0x0a4d0, 0x1d0b6, 0x0d250, 0x0d520, 0x0dd45,
        0x0b5a0
    ]

    function formatLunarDate(dt) {
        const y = dt.getFullYear()
        if (y < 2020 || y > 2040)
            return ""
        const baseUtc = Date.UTC(2020, 0, 25)
        const curUtc = Date.UTC(y, dt.getMonth(), dt.getDate())
        let offset = Math.floor((curUtc - baseUtc) / 86400000)
        if (offset < 0)
            return ""

        function leapMonth(year) { return root.lunarTable[year - 2020] & 0xf }
        function leapDays(year) {
            return leapMonth(year) ? ((root.lunarTable[year - 2020] & 0x10000) ? 30 : 29) : 0
        }
        function monthDays(year, month) {
            return (root.lunarTable[year - 2020] & (0x10000 >> month)) ? 30 : 29
        }
        function yearDays(year) {
            let sum = 348
            const info = root.lunarTable[year - 2020]
            for (let m = 0x8000; m > 0x8; m >>= 1) {
                if (info & m) sum += 1
            }
            return sum + leapDays(year)
        }

        let ly = 2020
        while (ly <= 2040) {
            const yd = yearDays(ly)
            if (offset < yd)
                break
            offset -= yd
            ly += 1
        }
        if (ly > 2040)
            return ""

        const lmLeap = leapMonth(ly)
        let isLeap = false
        let lm = 1
        while (lm <= 12) {
            let md = 0
            if (lmLeap > 0 && lm === lmLeap + 1 && !isLeap) {
                lm -= 1
                isLeap = true
                md = leapDays(ly)
            } else {
                md = monthDays(ly, lm)
            }
            if (offset < md)
                break
            offset -= md
            if (isLeap && lm === lmLeap)
                isLeap = false
            lm += 1
        }

        const ld = offset + 1
        const lunarMonths = ["正", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "腊"]
        const dayTens = ["初", "十", "廿", "三"]
        const dayOnes = ["日", "一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]
        let dayText = ""
        if (ld === 10) dayText = "初十"
        else if (ld === 20) dayText = "二十"
        else if (ld === 30) dayText = "三十"
        else dayText = dayTens[Math.floor(ld / 10)] + dayOnes[ld % 10]

        const prefix = root.t("demo.clock.lunarPrefix")
        return (prefix ? prefix + " " : "") + (isLeap ? "闰" : "") + lunarMonths[lm - 1] + "月" + dayText
    }

    readonly property string clockYearMonth: t("demo.clock.ym")
        .replace("{year}", String(now.getFullYear()))
        .replace("{monthNumber}", String(now.getMonth() + 1))
        .replace("{monthName}", monthNames[now.getMonth()])
    readonly property string clockTime: pad2(now.getHours()) + ":" + pad2(now.getMinutes())
    readonly property string clockLunar: formatLunarDate(now)
    readonly property string clockDateWeek: t("demo.clock.day").replace("{day}", String(now.getDate()))
        + " " + weekNames[now.getDay()]

    Timer {
        interval: 1000
        repeat: true
        running: root.visible && root.cardId === "clock"
        onTriggered: root.now = new Date()
    }

    Timer {
        interval: 7000
        repeat: true
        running: root.visible && root.cardId === "banner" && !bannerHover.hovered
        onTriggered: root.bannerIndex = (root.bannerIndex + 1) % root.bannerSlides.length
    }

    // ---------- 时间日期（参考图三段右对齐：上 年月 → 中 大号时间 → 下 农历 + 日期星期） ----------
    Item {
        id: clockArea
        anchors.fill: parent
        anchors.rightMargin: 24
        visible: root.cardId === "clock"

        readonly property int ymSize: Math.max(13, Math.min(22, Math.round(height * 0.165)))
        readonly property int timeSize: Math.max(32, Math.min(60, Math.round(height * 0.42)))
        readonly property int dateSize: Math.max(15, Math.min(25, Math.round(height * 0.185)))
        readonly property int lunarSize: Math.max(11, Math.min(16, Math.round(height * 0.125)))

        Column {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2

            Text {
                anchors.right: parent.right
                text: root.clockYearMonth
                color: root.inkMuted
                font.pixelSize: clockArea.ymSize
                font.weight: Font.Normal
                font.letterSpacing: 0.4
                font.family: ctrl.effectiveAppFont
            }

            Text {
                anchors.right: parent.right
                text: root.clockTime
                color: root.ink
                font.pixelSize: clockArea.timeSize
                font.weight: Font.Medium
                font.letterSpacing: 0.8
                lineHeight: 0.96
                font.family: ctrl.effectiveAppFont
            }

            Row {
                anchors.right: parent.right
                spacing: 12

                Text {
                    visible: text !== ""
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 2
                    text: root.clockLunar
                    color: root.inkMuted
                    font.pixelSize: clockArea.lunarSize
                    font.weight: Font.Normal
                    font.family: ctrl.effectiveAppFont
                }

                Text {
                    id: dateWeekText
                    anchors.bottom: parent.bottom
                    text: root.clockDateWeek
                    color: root.ink
                    font.pixelSize: clockArea.dateSize
                    font.weight: Font.Normal
                    font.letterSpacing: 0.3
                    font.family: ctrl.effectiveAppFont
                }
            }
        }
    }

    // ---------- 倒计日（卡片内水平垂直真居中，字号随卡片高度自适应） ----------
    Item {
        id: ddayArea
        anchors.fill: parent
        anchors.leftMargin: 22
        anchors.rightMargin: 22
        visible: root.cardId === "dday"

        readonly property int titleSize: Math.max(11, Math.min(20, Math.round(height * 0.19)))
        readonly property int valueSize: Math.max(22, Math.min(52, Math.round(height * 0.42)))

        Column {
            anchors.centerIn: parent
            spacing: Math.max(2, Math.round(ddayArea.height * 0.04))

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.t("demo.dday.title")
                color: root.inkMuted
                font.pixelSize: ddayArea.titleSize
                font.weight: Font.Medium
                font.family: ctrl.effectiveAppFont
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.t("demo.dday.value")
                color: root.accent
                font.pixelSize: ddayArea.valueSize
                font.bold: true
                lineHeight: 1.0
                font.family: ctrl.effectiveAppFont
            }
        }
    }

    // ---------- 天气（清爽居中 + 暖色晴天点缀，字号随卡片高度自适应） ----------
    Item {
        id: weatherArea
        anchors.fill: parent
        anchors.leftMargin: 22
        anchors.rightMargin: 22
        visible: root.cardId === "weather"

        readonly property int citySize: Math.max(11, Math.min(20, Math.round(height * 0.19)))
        readonly property int tempSize: Math.max(20, Math.min(48, Math.round(height * 0.37)))
        readonly property int condSize: Math.max(13, Math.min(26, Math.round(height * 0.22)))
        readonly property int dotSize: Math.max(8, Math.min(16, Math.round(height * 0.15)))

        Column {
            anchors.centerIn: parent
            spacing: Math.max(2, Math.round(weatherArea.height * 0.05))

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.t("demo.weather.city")
                color: root.inkMuted
                font.pixelSize: weatherArea.citySize
                font.weight: Font.Medium
                font.letterSpacing: 0.5
                font.family: ctrl.effectiveAppFont
            }

            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: Math.max(6, Math.round(weatherArea.height * 0.11))

                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: weatherArea.dotSize
                    height: weatherArea.dotSize
                    radius: width / 2
                    color: "#F59E0B"
                }

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.t("demo.weather.temperature")
                    color: root.ink
                    font.pixelSize: weatherArea.tempSize
                    font.bold: true
                    font.family: ctrl.effectiveAppFont
                }

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.t("demo.weather.condition")
                    color: root.inkMuted
                    font.pixelSize: weatherArea.condSize
                    font.weight: Font.Medium
                    font.family: ctrl.effectiveAppFont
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
                            font.family: ctrl.effectiveAppFont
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
                            font.family: ctrl.effectiveAppFont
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
                        font.family: ctrl.effectiveAppFont
                    }
                }
            }
        }
    }

    // ---------- 文字 / 标语（突出大字号 Markdown，支持自动换行或横向滚动） ----------
    Item {
        id: bannerArea
        anchors.fill: parent
        anchors.rightMargin: 24
        clip: true
        visible: root.cardId === "banner"

        HoverHandler {
            id: bannerHover
            enabled: root.cardId === "banner"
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

            // 模式 1：自动换行（高度不足时可上下滚动阅读，不截断省略）
            Flickable {
                id: wrapFlick
                visible: root.bannerOverflowMode !== "scroll"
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
                    text: root.activeBannerMarkdown
                    textFormat: Text.MarkdownText
                    wrapMode: Text.Wrap
                    color: root.ink
                    linkColor: root.accent
                    font.pixelSize: 19
                    font.weight: Font.Medium
                    lineHeight: 1.32
                    onLinkActivated: (link) => Qt.openUrlExternally(link)
                    font.family: ctrl.effectiveAppFont
                }
            }

            // 模式 2：横向滚动（超出宽度时平滑无缝跑马灯，悬停原地暂停）
            Item {
                id: marqueeClip
                visible: root.bannerOverflowMode === "scroll"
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
                    target: root
                    function onBannerIndexChanged() {
                        marqueeTrack.x = 0
                        if (marqueeAnim.running)
                            marqueeAnim.restart()
                    }
                    function onBannerOverflowModeChanged() {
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
                        text: root.activeBannerSingleLine
                        textFormat: Text.MarkdownText
                        wrapMode: Text.NoWrap
                        color: root.ink
                        linkColor: root.accent
                        font.pixelSize: 20
                        font.weight: Font.Medium
                        onLinkActivated: (link) => Qt.openUrlExternally(link)
                        font.family: ctrl.effectiveAppFont
                    }

                    Text {
                        visible: marqueeClip.shouldScroll
                        x: marqueePrimary.implicitWidth + marqueeClip.gap
                        anchors.verticalCenter: parent.verticalCenter
                        text: root.activeBannerSingleLine
                        textFormat: Text.MarkdownText
                        wrapMode: Text.NoWrap
                        color: root.ink
                        linkColor: root.accent
                        font.pixelSize: 20
                        font.weight: Font.Medium
                        onLinkActivated: (link) => Qt.openUrlExternally(link)
                        font.family: ctrl.effectiveAppFont
                    }

                    SequentialAnimation on x {
                        id: marqueeAnim
                        running: root.cardId === "banner"
                            && root.bannerOverflowMode === "scroll"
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
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                spacing: 5

                Repeater {
                    model: root.bannerSlides.length

                    delegate: Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: index === root.bannerIndex ? 14 : 5
                        height: 4
                        radius: 2
                        color: index === root.bannerIndex ? root.accent : root.inkSoft
                        opacity: index === root.bannerIndex ? 0.9 : 0.35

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
                        text: root.bannerOverflowMode === "scroll"
                            ? root.t("demo.banner.mode.scroll")
                            : root.t("demo.banner.mode.wrap")
                        color: modeMouse.containsMouse ? root.accent : root.inkMuted
                        font.pixelSize: 10
                        font.weight: Font.Medium
                        font.family: ctrl.effectiveAppFont
                    }

                    MouseArea {
                        id: modeMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.bannerOverflowModeToggleRequested()
                    }
                }

                Rectangle {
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
                        onClicked: root.bannerIndex = (root.bannerIndex + root.bannerSlides.length - 1) % root.bannerSlides.length
                    }
                }

                Rectangle {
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
                            font.family: ctrl.effectiveAppFont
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
                        font.family: ctrl.effectiveAppFont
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
                        font.family: ctrl.effectiveAppFont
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
