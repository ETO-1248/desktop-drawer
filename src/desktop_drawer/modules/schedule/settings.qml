import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI
import DeskDrawerUI

// 官方日程 / 课表模块总控设置页（ClassIsland / CSES 导入导出 + 单双周配置 + 按日可视化课表编辑）
Column {
    id: root

    property var bridge: null
    property bool syncingControls: false
    readonly property var hostWin: Window.window
    spacing: 4

    function t(key, fallback) {
        if (bridge && bridge.strings && bridge.strings[key])
            return bridge.strings[key]
        return fallback || ""
    }

    function parseIsoDate(iso) {
        if (!iso || iso.length < 10)
            return null
        const parts = iso.split("-")
        if (parts.length !== 3)
            return null
        const y = parseInt(parts[0], 10)
        const m = parseInt(parts[1], 10)
        const d = parseInt(parts[2], 10)
        if (isNaN(y) || isNaN(m) || isNaN(d))
            return null
        return new Date(y, m - 1, d)
    }

    function formatIsoDate(dt) {
        if (!dt || isNaN(dt.getTime()))
            return ""
        const y = dt.getFullYear()
        const m = dt.getMonth() + 1
        const d = dt.getDate()
        return y + "-" + (m < 10 ? "0" + m : "" + m) + "-" + (d < 10 ? "0" + d : "" + d)
    }

    function syncFields() {
        if (!bridge)
            return
        syncingControls = true
        const dt = parseIsoDate(bridge.semesterStart)
        if (dt && typeof semesterPicker !== "undefined" && semesterPicker)
            semesterPicker.selectedDate = dt
        syncingControls = false
    }

    onBridgeChanged: syncFields()
    Component.onCompleted: syncFields()

    Connections {
        target: root.bridge
        ignoreUnknownSignals: true
        function onConfigChanged() { root.syncFields() }
        function onImportFinished(ok, message) {
            if (root.hostWin && root.hostWin.showToast)
                root.hostWin.showToast(ok ? "success" : "warning", message, "", 2400)
        }
    }

    // 分组 1：课表与日历导入
    Text {
        typography: Typography.BodyStrong
        text: root.t("schedule.settings.profileSection", "Timetable & Calendar")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_agenda_20_regular"
        title: (root.bridge && root.bridge.profileName)
            ? root.bridge.profileName
            : root.t("schedule.settings.profileTitle", "Timetable Profile")
        description: root.bridge ? root.bridge.profileSummary : ""

        RowLayout {
            spacing: 8

            Button {
                highlighted: true
                icon.name: "ic_fluent_arrow_download_20_regular"
                text: root.t("schedule.settings.importBtn", "Import ClassIsland / CSES")
                onClicked: if (root.bridge) root.bridge.importClassIslandFile()
            }

            Button {
                icon.name: "ic_fluent_arrow_upload_20_regular"
                text: root.t("schedule.settings.exportBtn", "Export ClassIsland")
                onClicked: if (root.bridge) root.bridge.exportClassIslandFile()
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_20_regular"
        title: root.t("schedule.settings.calendarTitle", "Calendar Events (.ics)")
        description: root.bridge ? root.bridge.calendarSummary : ""

        RowLayout {
            spacing: 6

            Button {
                highlighted: true
                icon.name: "ic_fluent_arrow_download_20_regular"
                text: root.t("schedule.settings.importIcsBtn", "Import .ics")
                onClicked: if (root.bridge) root.bridge.importCalendarFile()
            }

            Button {
                enabled: !(root.bridge && root.bridge.calendarSyncing)
                icon.name: "ic_fluent_globe_20_regular"
                text: (root.bridge && root.bridge.calendarSyncing)
                    ? root.t("schedule.settings.syncing", "Syncing…")
                    : root.t("schedule.settings.subscribeUrlBtn", "Subscribe URL")
                onClicked: {
                    icsUrlDialogLoader.active = true
                    if (icsUrlDialogLoader.item)
                        icsUrlDialogLoader.item.openFresh(root.bridge ? root.bridge.calendarUrl : "")
                }
            }

            Button {
                icon.name: "ic_fluent_add_20_regular"
                text: root.t("schedule.settings.addEventBtn", "Add")
                onClicked: {
                    addCalEventDialogLoader.active = true
                    if (addCalEventDialogLoader.item)
                        addCalEventDialogLoader.item.openFresh()
                }
            }
        }
    }

    // 已导入或手动添加的日历日程列表
    Frame {
        visible: root.bridge && root.bridge.calendarEventCount > 0
        width: parent.width
        padding: 10

        ColumnLayout {
            width: parent.width
            spacing: 6

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Text {
                    Layout.fillWidth: true
                    typography: Typography.Caption
                    color: Theme.currentTheme.colors.textSecondaryColor
                    text: root.bridge ? root.bridge.calendarSummary : ""
                }

                Button {
                    flat: true
                    icon.name: "ic_fluent_delete_20_regular"
                    text: root.t("schedule.settings.clearCalendarBtn", "Clear")
                    onClicked: if (root.bridge) root.bridge.clearCalendarEvents()
                }
            }

            ListView {
                id: calEventList
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(180, Math.max(40, count * 38))
                clip: true
                spacing: 4
                model: root.bridge ? root.bridge.calendarEvents : []

                ScrollBar.vertical: ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                delegate: RowLayout {
                    width: calEventList.width - 10
                    height: 34
                    spacing: 8

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1

                        Text {
                            Layout.fillWidth: true
                            typography: Typography.BodyStrong
                            elide: Text.ElideRight
                            text: modelData.title || ""
                        }

                        Text {
                            Layout.fillWidth: true
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            elide: Text.ElideRight
                            text: modelData.meta || ""
                        }
                    }

                    ToolButton {
                        flat: true
                        icon.name: "ic_fluent_delete_20_regular"
                        onClicked: if (root.bridge) root.bridge.removeCalendarEvent(modelData.id)
                    }
                }
            }
        }
    }

    // 分组 2：学期与显示选项
    Item { width: 1; height: 8 }

    Text {
        typography: Typography.BodyStrong
        text: root.t("schedule.settings.displaySection", "Schedule & Display")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_20_regular"
        title: root.t("schedule.settings.semesterStart", "Semester start")
        description: root.bridge ? root.bridge.currentWeekSummary : ""

        CalendarDatePicker {
            id: semesterPicker
            Layout.preferredWidth: 170
            textFormat: "yyyy-MM-dd"
            placeholderText: root.t("schedule.settings.pickDate", "Pick a date")
            onDateSelected: (dt) => {
                if (!root.syncingControls && root.bridge) {
                    const iso = root.formatIsoDate(dt)
                    if (iso !== "")
                        root.bridge.setSemesterStart(iso)
                }
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_arrow_repeat_all_20_regular"
        title: root.t("schedule.settings.weekCycle", "Week rotation cycle")
        description: root.t("schedule.settings.weekCycleDesc", "")

        ScrollComboBox {
            Layout.preferredWidth: 160
            model: [
                root.t("schedule.settings.cycle.1", "Every week"),
                root.t("schedule.settings.cycle.2", "Odd / Even weeks"),
                root.t("schedule.settings.cycle.3", "3-week cycle"),
                root.t("schedule.settings.cycle.4", "4-week cycle")
            ]
            currentIndex: root.bridge ? Math.max(0, Math.min(3, root.bridge.weekCycleTotal - 1)) : 1
            onActivated: (idx) => {
                if (root.bridge)
                    root.bridge.setWeekCycleTotal(idx + 1)
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_clock_20_regular"
        title: root.t("schedule.settings.showBreaks", "Show break periods")

        Switch {
            checked: root.bridge ? root.bridge.showBreaks : false
            checkedText: ""
            uncheckedText: ""
            onToggled: if (root.bridge) root.bridge.setShowBreaks(checked)
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_day_20_regular"
        title: root.t("schedule.settings.showTeacher", "Show teacher info")

        Switch {
            checked: root.bridge ? root.bridge.showTeacher : true
            checkedText: ""
            uncheckedText: ""
            onToggled: if (root.bridge) root.bridge.setShowTeacher(checked)
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_20_regular"
        title: root.t("schedule.settings.showCalendarEvents", "Show calendar events")

        Switch {
            checked: root.bridge ? root.bridge.showCalendarEvents : true
            checkedText: ""
            uncheckedText: ""
            onToggled: if (root.bridge) root.bridge.setShowCalendarEvents(checked)
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_checkmark_20_regular"
        title: root.t("schedule.settings.hideFinished", "Hide finished classes")

        Switch {
            checked: root.bridge ? root.bridge.hideFinished : false
            checkedText: ""
            uncheckedText: ""
            onToggled: if (root.bridge) root.bridge.setHideFinished(checked)
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_agenda_20_regular"
        title: root.t("schedule.settings.maxVisible", "Max visible items")
        description: root.t("schedule.settings.maxVisibleDesc", "")

        Slider {
            id: maxVisibleSlider
            Layout.preferredWidth: 170
            from: 0
            to: 10
            stepSize: 1
            snapMode: Slider.SnapOnRelease
            Component.onCompleted: value = root.bridge ? root.bridge.maxVisible : 0

            Connections {
                target: root
                function onBridgeChanged() {
                    if (!maxVisibleSlider.pressed && root.bridge)
                        maxVisibleSlider.value = root.bridge.maxVisible
                }
            }
            Connections {
                target: root.bridge
                ignoreUnknownSignals: true
                function onConfigChanged() {
                    if (!maxVisibleSlider.pressed && root.bridge)
                        maxVisibleSlider.value = root.bridge.maxVisible
                }
            }

            onMoved: {
                if (!pressed && root.bridge)
                    root.bridge.setMaxVisible(Math.round(value))
            }
            onPressedChanged: {
                if (!pressed && root.bridge)
                    root.bridge.setMaxVisible(Math.round(value))
            }
        }
        Text {
            Layout.preferredWidth: 56
            horizontalAlignment: Text.AlignRight
            typography: Typography.Caption
            color: Theme.currentTheme.colors.textSecondaryColor
            text: {
                const n = Math.round(maxVisibleSlider.value)
                return n <= 0
                    ? root.t("schedule.settings.maxVisibleAll", "All")
                    : (n + root.t("schedule.settings.countUnit", ""))
            }
        }
    }

    // 分组 3：按星期编辑课程
    Item { width: 1; height: 8 }

    RowLayout {
        width: parent.width
        spacing: 8

        Text {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignVCenter
            typography: Typography.BodyStrong
            text: root.t("schedule.settings.editorSection", "Daily Classes")
        }

        ScrollComboBox {
            Layout.preferredWidth: 112
            readonly property var weekdayOrder: [1, 2, 3, 4, 5, 6, 0]
            model: [
                root.t("schedule.day.mon", "Mon"),
                root.t("schedule.day.tue", "Tue"),
                root.t("schedule.day.wed", "Wed"),
                root.t("schedule.day.thu", "Thu"),
                root.t("schedule.day.fri", "Fri"),
                root.t("schedule.day.sat", "Sat"),
                root.t("schedule.day.sun", "Sun")
            ]
            currentIndex: {
                const wd = root.bridge ? root.bridge.editWeekday : 1
                const i = weekdayOrder.indexOf(wd)
                return i >= 0 ? i : 0
            }
            onActivated: (idx) => {
                if (root.bridge && idx >= 0 && idx < weekdayOrder.length)
                    root.bridge.setEditWeekday(weekdayOrder[idx])
            }
        }

        ScrollComboBox {
            visible: root.bridge ? root.bridge.weekCycleTotal > 1 : true
            Layout.preferredWidth: 118
            model: {
                const total = root.bridge ? root.bridge.weekCycleTotal : 2
                const out = [root.t("schedule.settings.div.all", "Every week")]
                if (total === 2) {
                    out.push(root.t("schedule.weekOdd", "Odd week"))
                    out.push(root.t("schedule.weekEven", "Even week"))
                } else {
                    for (let i = 1; i <= total; ++i)
                        out.push(root.t("schedule.settings.div.nth", "Week ") + i)
                }
                return out
            }
            currentIndex: root.bridge ? root.bridge.editWeekDiv : 0
            onActivated: (idx) => {
                if (root.bridge)
                    root.bridge.setEditWeekDiv(idx)
            }
        }

        Button {
            icon.name: "ic_fluent_add_20_regular"
            text: root.t("schedule.settings.addClass", "Add")
            onClicked: if (root.bridge) root.bridge.addClassRow()
        }
    }

    Item { width: 1; height: 2 }

    Text {
        visible: !root.bridge || (root.bridge.editorEntries || []).length === 0
        width: parent.width
        typography: Typography.Caption
        color: Theme.currentTheme.colors.textSecondaryColor
        text: root.t("schedule.settings.noClassesForDay", "No classes configured for this day.")
    }

    Repeater {
        model: root.bridge ? root.bridge.editorEntries : []

        delegate: Frame {
            width: root.width
            padding: 10

            RowLayout {
                width: parent.width
                spacing: 8

                TextField {
                    id: startField
                    Layout.preferredWidth: 72
                    text: modelData.start
                    placeholderText: "08:00"
                    onEditingFinished: {
                        if (root.bridge)
                            root.bridge.updateClassRow(modelData.index, text, endField.text, subjectField.text, teacherField.text)
                    }
                }

                Text {
                    typography: Typography.Caption
                    color: Theme.currentTheme.colors.textSecondaryColor
                    text: "–"
                }

                TextField {
                    id: endField
                    Layout.preferredWidth: 72
                    text: modelData.end
                    placeholderText: "08:45"
                    onEditingFinished: {
                        if (root.bridge)
                            root.bridge.updateClassRow(modelData.index, startField.text, text, subjectField.text, teacherField.text)
                    }
                }

                TextField {
                    id: subjectField
                    Layout.fillWidth: true
                    text: modelData.subject
                    placeholderText: root.t("schedule.settings.subjectPlaceholder", "Subject")
                    onEditingFinished: {
                        if (root.bridge)
                            root.bridge.updateClassRow(modelData.index, startField.text, endField.text, text, teacherField.text)
                    }
                }

                TextField {
                    id: teacherField
                    Layout.preferredWidth: 104
                    text: modelData.teacher
                    placeholderText: root.t("schedule.settings.teacherPlaceholder", "Teacher / Room")
                    onEditingFinished: {
                        if (root.bridge)
                            root.bridge.updateClassRow(modelData.index, startField.text, endField.text, subjectField.text, text)
                    }
                }

                ToolButton {
                    icon.name: "ic_fluent_arrow_up_20_regular"
                    enabled: modelData.index > 0
                    onClicked: if (root.bridge) root.bridge.moveClassRow(modelData.index, -1)
                }

                ToolButton {
                    icon.name: "ic_fluent_arrow_down_20_regular"
                    enabled: root.bridge && modelData.index < (root.bridge.editorEntries.length - 1)
                    onClicked: if (root.bridge) root.bridge.moveClassRow(modelData.index, 1)
                }

                ToolButton {
                    icon.name: "ic_fluent_delete_20_regular"
                    onClicked: if (root.bridge) root.bridge.removeClassRow(modelData.index)
                }
            }
        }
    }

    Item { width: 1; height: 8 }

    // 网络 .ics 日历订阅弹窗（按需懒加载，关闭后自动销毁）
    Loader {
        id: icsUrlDialogLoader
        active: false
        sourceComponent: Dialog {
            id: icsUrlDialog
            parent: Overlay.overlay
            anchors.centerIn: parent
            modal: true
            title: root.t("schedule.settings.subscribeUrlTitle", "Subscribe to Calendar (.ics)")

            function openFresh(initialUrl) {
                icsUrlInput.text = initialUrl || ""
                open()
                icsUrlInput.forceActiveFocus()
            }

            onClosed: icsUrlDialogLoader.active = false

            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 400
                spacing: 10

                Text {
                    Layout.fillWidth: true
                    typography: Typography.Caption
                    color: Theme.currentTheme.colors.textSecondaryColor
                    wrapMode: Text.Wrap
                    text: root.t("schedule.settings.subscribeUrlDesc", "Enter an https:// or webcal:// iCalendar (.ics) subscription link")
                }

                TextField {
                    id: icsUrlInput
                    Layout.fillWidth: true
                    placeholderText: "https://example.com/calendar.ics"
                    onAccepted: {
                        if (root.bridge && text.trim() !== "") {
                            root.bridge.syncCalendarUrl(text)
                            icsUrlDialog.accept()
                        }
                    }
                }
            }

            footer: DialogButtonBox {
                Button {
                    text: root.t("schedule.settings.cancel", "Cancel")
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                    onClicked: icsUrlDialog.reject()
                }
                Button {
                    highlighted: true
                    text: root.t("schedule.settings.syncNowBtn", "Import & Sync")
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                    onClicked: {
                        if (root.bridge && icsUrlInput.text.trim() !== "")
                            root.bridge.syncCalendarUrl(icsUrlInput.text)
                        icsUrlDialog.accept()
                    }
                }
            }
        }
    }

    // 新增单次日历日程弹窗（按需懒加载，关闭后自动销毁释放日历选择器内存）
    Loader {
        id: addCalEventDialogLoader
        active: false
        sourceComponent: Dialog {
            id: addCalEventDialog
            parent: Overlay.overlay
            anchors.centerIn: parent
            modal: true
            title: root.t("schedule.settings.addEventTitle", "Add Calendar Event")

            function openFresh() {
                evTitleInput.text = ""
                evDatePicker.selectedDate = new Date()
                evAllDaySwitch.checked = false
                evStartInput.text = "09:00"
                evEndInput.text = "10:00"
                evLocationInput.text = ""
                open()
                evTitleInput.forceActiveFocus()
            }

            onClosed: addCalEventDialogLoader.active = false

            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 380
                spacing: 10

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        typography: Typography.BodyStrong
                        text: root.t("schedule.settings.eventTitle", "Event title")
                    }
                    TextField {
                        id: evTitleInput
                        Layout.fillWidth: true
                        placeholderText: root.t("schedule.settings.eventTitlePlaceholder", "Meeting, exam, reminder…")
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        typography: Typography.BodyStrong
                        text: root.t("schedule.settings.eventDate", "Date")
                    }
                    CalendarDatePicker {
                        id: evDatePicker
                        Layout.fillWidth: true
                        textFormat: "yyyy-MM-dd"
                        placeholderText: root.t("schedule.settings.pickDate", "Pick a date")
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Text {
                        Layout.fillWidth: true
                        typography: Typography.BodyStrong
                        text: root.t("schedule.allDay", "All day")
                    }
                    Switch {
                        id: evAllDaySwitch
                        checked: false
                        checkedText: ""
                        uncheckedText: ""
                    }
                }

                RowLayout {
                    visible: !evAllDaySwitch.checked
                    Layout.fillWidth: true
                    spacing: 8

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        Text {
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            text: root.t("schedule.settings.startTime", "Start")
                        }
                        TextField {
                            id: evStartInput
                            Layout.fillWidth: true
                            text: "09:00"
                            placeholderText: "09:00"
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        Text {
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            text: root.t("schedule.settings.endTime", "End")
                        }
                        TextField {
                            id: evEndInput
                            Layout.fillWidth: true
                            text: "10:00"
                            placeholderText: "10:00"
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text {
                        typography: Typography.BodyStrong
                        text: root.t("schedule.settings.eventLocation", "Location / note")
                    }
                    TextField {
                        id: evLocationInput
                        Layout.fillWidth: true
                        placeholderText: root.t("schedule.settings.teacherPlaceholder", "Location / note")
                    }
                }
            }

            footer: DialogButtonBox {
                Button {
                    text: root.t("schedule.settings.cancel", "Cancel")
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                    onClicked: addCalEventDialog.reject()
                }
                Button {
                    highlighted: true
                    text: root.t("schedule.settings.confirmAdd", "Confirm")
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                    onClicked: {
                        if (root.bridge && evTitleInput.text.trim() !== "") {
                            const iso = root.formatIsoDate(evDatePicker.selectedDate)
                            root.bridge.addCalendarEvent(
                                evTitleInput.text,
                                iso,
                                evStartInput.text,
                                evEndInput.text,
                                evAllDaySwitch.checked,
                                evLocationInput.text
                            )
                        }
                        addCalEventDialog.accept()
                    }
                }
            }
        }
    }
}
