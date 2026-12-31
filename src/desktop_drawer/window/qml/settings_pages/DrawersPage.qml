import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI

// 参考 Fluent Launcher 实例列表页：大标题 + 快捷工具/筛选条 + 路径信息行 + 简洁可点击列表卡片（点 > 进入独立配置页）
FluentPage {
    id: page

    readonly property var hostWin: Window.window
    property int filterMode: 0 // 0=all, 1=visible, 2=hidden, 3=autoCollapse

    title: ctrl.strings["settings.tab.drawers"] || ""
    horizontalPadding: 44
    spacing: 12

    function matchesFilter(isHidden, isAuto) {
        if (filterMode === 1)
            return !isHidden
        if (filterMode === 2)
            return isHidden
        if (filterMode === 3)
            return isAuto
        return true
    }

    // 顶部操作与筛选工具条（紧贴页面大标题下方，与参考图一致）
    Flow {
        Layout.fillWidth: true
        spacing: 10

        Button {
            highlighted: true
            icon.name: "ic_fluent_save_20_regular"
            text: (ctrl.strings["settings.save"] || "Save") + " (Ctrl+S)"
            onClicked: {
                if (page.hostWin)
                    page.hostWin.saveSettings()
            }
        }

        Button {
            icon.name: "ic_fluent_panel_right_expand_20_regular"
            text: ctrl.strings["drawer.expandAll"] || "Expand All"
            onClicked: ctrl.expandAll()
        }

        Button {
            icon.name: "ic_fluent_panel_right_20_regular"
            text: ctrl.strings["drawer.foldAll"] || "Fold All"
            onClicked: ctrl.foldAll()
        }

        Button {
            visible: ctrl.dirty
            flat: true
            icon.name: "ic_fluent_arrow_reset_20_regular"
            text: ctrl.strings["settings.unsaved.discard"] || "Discard"
            onClicked: {
                if (page.hostWin)
                    page.hostWin.discardDraft()
            }
        }

        Row {
            height: 32
            spacing: 8

            Icon {
                anchors.verticalCenter: parent.verticalCenter
                name: "ic_fluent_filter_20_regular"
                size: 16
                color: Theme.currentTheme.colors.textSecondaryColor
            }

            Text {
                anchors.verticalCenter: parent.verticalCenter
                typography: Typography.Body
                color: Theme.currentTheme.colors.textSecondaryColor
                text: ctrl.strings["settings.filter.label"] || "Filter"
            }

            ComboBox {
                anchors.verticalCenter: parent.verticalCenter
                implicitWidth: 112
                model: [
                    ctrl.strings["settings.filter.all"] || "All",
                    ctrl.strings["settings.filter.visible"] || "Visible",
                    ctrl.strings["settings.filter.hidden"] || "Hidden",
                    ctrl.strings["settings.filter.auto"] || "Auto-collapse"
                ]
                currentIndex: page.filterMode
                onActivated: (index) => page.filterMode = index
            }
        }
    }

    // 轻量配置路径提示（参考图中的青蓝色路径行）
    Text {
        Layout.fillWidth: true
        typography: Typography.Caption
        color: Theme.currentTheme.colors.textAccentColor
        text: "data/layout.json  ·  data/settings.json"
    }

    // 未保存草稿提示条（仅脏草稿时出现）
    InfoBar {
        Layout.fillWidth: true
        visible: ctrl.dirty
        severity: Severity.Warning
        closable: false
        title: ctrl.strings["settings.unsaved"] || ""
        text: ctrl.strings["settings.general.note"] || ""
    }

    // 抽屉卡片列表（简洁半透明卡片：左图标块 + 标题与小标签胶囊 + 右侧 > 进入独立详情配置页）
    Column {
        Layout.fillWidth: true
        spacing: 8

        Repeater {
            model: page.hostWin ? page.hostWin.drawerModel : null

            delegate: Frame {
                id: cardItem

                visible: page.matchesFilter(hidden, autoCollapse)
                width: parent.width
                height: visible ? 72 : 0
                hoverable: true
                padding: 0
                opacity: cardTap.pressed ? 0.72 : 1.0

                Behavior on opacity { NumberAnimation { duration: 100 } }

                TapHandler {
                    id: cardTap
                    onTapped: {
                        if (page.hostWin)
                            page.hostWin.openDrawerDetail(cardId)
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    acceptedButtons: Qt.NoButton
                    cursorShape: Qt.PointingHandCursor
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 16
                    anchors.rightMargin: 18
                    spacing: 14

                    // 左侧图标徽标块（对标参考图 40×40 图标块）
                    Rectangle {
                        Layout.alignment: Qt.AlignVCenter
                        Layout.preferredWidth: 40
                        Layout.preferredHeight: 40
                        radius: 8
                        color: Qt.alpha(Theme.currentTheme.colors.primaryColor, 0.16)
                        border.width: 1
                        border.color: Qt.alpha(Theme.currentTheme.colors.primaryColor, 0.25)

                        Icon {
                            anchors.centerIn: parent
                            name: page.hostWin ? page.hostWin.moduleIconName(cardId) : "ic_fluent_grid_20_regular"
                            size: 20
                            color: Theme.currentTheme.colors.textAccentColor
                        }
                    }

                    // 中间：标题 + 紧凑标签胶囊行
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignVCenter
                        spacing: 5

                        Text {
                            Layout.fillWidth: true
                            typography: Typography.BodyStrong
                            elide: Text.ElideRight
                            text: ctrl.strings["module." + cardId] || cardId
                        }

                        Row {
                            spacing: 6

                            // 模块 ID 胶囊
                            Rectangle {
                                height: 20
                                width: idTag.implicitWidth + 12
                                radius: 4
                                color: Qt.alpha(Theme.currentTheme.colors.primaryColor, 0.18)

                                Text {
                                    id: idTag
                                    anchors.centerIn: parent
                                    typography: Typography.Caption
                                    color: Theme.currentTheme.colors.textAccentColor
                                    text: cardId
                                }
                            }

                            // 行为摘要胶囊（延迟 / 阈值）
                            Rectangle {
                                height: 20
                                width: metricTag.implicitWidth + 12
                                radius: 4
                                color: Theme.currentTheme.colors.controlColor

                                Text {
                                    id: metricTag
                                    anchors.centerIn: parent
                                    typography: Typography.Caption
                                    color: Theme.currentTheme.colors.textSecondaryColor
                                    text: collapseDelay + " ms · " + swipeThreshold + " px"
                                }
                            }

                            // 自动收起开启胶囊
                            Rectangle {
                                visible: autoCollapse
                                height: 20
                                width: autoTag.implicitWidth + 12
                                radius: 4
                                color: Qt.alpha(Theme.currentTheme.colors.primaryColor, 0.22)

                                Text {
                                    id: autoTag
                                    anchors.centerIn: parent
                                    typography: Typography.Caption
                                    color: Theme.currentTheme.colors.textAccentColor
                                    text: ctrl.strings["drawer.autoBadge"] || "Auto-collapse"
                                }
                            }

                            // 已收起胶囊
                            Rectangle {
                                visible: folded
                                height: 20
                                width: foldedTag.implicitWidth + 12
                                radius: 4
                                color: Theme.currentTheme.colors.systemCautionBackgroundColor

                                Text {
                                    id: foldedTag
                                    anchors.centerIn: parent
                                    typography: Typography.Caption
                                    color: Theme.currentTheme.colors.systemCautionColor
                                    text: ctrl.strings["drawer.foldedBadge"] || "Folded"
                                }
                            }

                            // 已隐藏胶囊
                            Rectangle {
                                visible: hidden
                                height: 20
                                width: hiddenTag.implicitWidth + 12
                                radius: 4
                                color: Theme.currentTheme.colors.controlColor

                                Text {
                                    id: hiddenTag
                                    anchors.centerIn: parent
                                    typography: Typography.Caption
                                    color: Theme.currentTheme.colors.textSecondaryColor
                                    text: ctrl.strings["drawer.hiddenBadge"] || "Hidden"
                                }
                            }
                        }
                    }

                    // 右侧 > 进入详情页箭头
                    Icon {
                        Layout.alignment: Qt.AlignVCenter
                        name: "ic_fluent_chevron_right_20_regular"
                        size: 16
                        color: Theme.currentTheme.colors.textSecondaryColor
                    }
                }
            }
        }
    }
}
