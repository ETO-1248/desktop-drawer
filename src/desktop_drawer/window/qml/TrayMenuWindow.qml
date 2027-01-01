import QtQuick
import QtQuick.Layouts
import QtQuick.Window as QtWin
import RinUI as Rin

// 纯无边框 RinUI Fluent 托盘右键悬浮菜单（显式使用 QtWin.Window，避免被 RinUI.Window 注入标题栏与三键）
QtWin.Window {
    id: win
    objectName: "trayMenuWindow"

    flags: Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint | Qt.WindowStaysOnTopHint
    color: "transparent"
    visible: false

    readonly property int shadowPad: 12
    readonly property int cardWidth: Math.max(168, menuContent.implicitWidth + 12)
    readonly property int cardHeight: menuContent.implicitHeight + 12

    width: cardWidth + shadowPad * 2
    height: cardHeight + shadowPad * 2

    function syncMenuFont() {
        if (ctrl && ctrl.effectiveAppFont)
            Rin.Utils.fontFamily = ctrl.effectiveAppFont
    }

    Component.onCompleted: syncMenuFont()

    Connections {
        target: ctrl
        function onFontChanged() { win.syncMenuFont() }
    }

    onVisibleChanged: {
        if (visible) {
            syncMenuFont()
            openAnim.restart()
            keyScope.forceActiveFocus()
        }
    }

    onActiveChanged: {
        if (!active && visible)
            visible = false
    }

    Item {
        id: keyScope
        anchors.fill: parent
        focus: true
        Keys.onEscapePressed: win.visible = false
    }

    Item {
        id: menuContainer
        x: win.shadowPad
        y: win.shadowPad
        width: win.cardWidth
        height: win.cardHeight

        transform: Translate {
            id: slideOffset
            y: 0
        }

        ParallelAnimation {
            id: openAnim
            NumberAnimation {
                target: menuContainer
                property: "opacity"
                from: 0.0
                to: 1.0
                duration: 120
                easing.type: Easing.OutCubic
            }
            NumberAnimation {
                target: slideOffset
                property: "y"
                from: 6
                to: 0
                duration: 140
                easing.type: Easing.OutCubic
            }
        }

        // 独立背景层（RinUI Fluent 圆角与配色）
        Rectangle {
            id: bgCard
            anchors.fill: parent
            radius: Rin.Theme.currentTheme.appearance.windowRadius
            color: Rin.Theme.currentTheme.colors.backgroundAcrylicColor
            border.width: 1
            border.color: ctrl.darkTheme
                ? Qt.rgba(1, 1, 1, 0.10)
                : Rin.Theme.currentTheme.colors.flyoutBorderColor

            layer.enabled: true
            layer.effect: Rin.Shadow {
                style: "flyout"
                source: bgCard
            }
        }

        ColumnLayout {
            id: menuContent
            anchors.fill: parent
            anchors.margins: 5
            spacing: 2

            // 1. 打开设置
            Rectangle {
                Layout.fillWidth: true
                implicitWidth: openRow.implicitWidth + 24
                implicitHeight: 32
                radius: Rin.Theme.currentTheme.appearance.buttonRadius
                color: openMouse.pressed
                    ? Rin.Theme.currentTheme.colors.subtleTertiaryColor
                    : (openMouse.containsMouse
                        ? Rin.Theme.currentTheme.colors.subtleSecondaryColor
                        : "transparent")

                Behavior on color { ColorAnimation { duration: 110; easing.type: Easing.OutQuart } }

                RowLayout {
                    id: openRow
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: 10
                    anchors.rightMargin: 12
                    spacing: 10

                    Rin.IconWidget {
                        icon: "ic_fluent_settings_20_regular"
                        size: 15
                        color: Rin.Theme.currentTheme.colors.textColor
                    }

                    Rin.Text {
                        Layout.fillWidth: true
                        typography: Rin.Typography.Body
                        wrapMode: Text.NoWrap
                        text: ctrl.strings["tray.openSettings"] || "打开设置"
                        color: Rin.Theme.currentTheme.colors.textColor
                    }
                }

                MouseArea {
                    id: openMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        win.visible = false
                        trayHost.openSettings()
                    }
                }
            }

            // 分隔线
            Rectangle {
                Layout.fillWidth: true
                Layout.leftMargin: 6
                Layout.rightMargin: 6
                Layout.topMargin: 2
                Layout.bottomMargin: 2
                implicitHeight: 1
                color: Rin.Theme.currentTheme.colors.dividerBorderColor
            }

            // 2. 一键展开
            Rectangle {
                Layout.fillWidth: true
                implicitWidth: expandRow.implicitWidth + 24
                implicitHeight: 32
                radius: Rin.Theme.currentTheme.appearance.buttonRadius
                color: expandMouse.pressed
                    ? Rin.Theme.currentTheme.colors.subtleTertiaryColor
                    : (expandMouse.containsMouse
                        ? Rin.Theme.currentTheme.colors.subtleSecondaryColor
                        : "transparent")

                Behavior on color { ColorAnimation { duration: 110; easing.type: Easing.OutQuart } }

                RowLayout {
                    id: expandRow
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: 10
                    anchors.rightMargin: 12
                    spacing: 10

                    Rin.IconWidget {
                        icon: "ic_fluent_panel_right_expand_20_regular"
                        size: 15
                        color: Rin.Theme.currentTheme.colors.textColor
                    }

                    Rin.Text {
                        Layout.fillWidth: true
                        typography: Rin.Typography.Body
                        wrapMode: Text.NoWrap
                        text: ctrl.strings["tray.expandAll"] || "一键展开"
                        color: Rin.Theme.currentTheme.colors.textColor
                    }
                }

                MouseArea {
                    id: expandMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        win.visible = false
                        trayHost.expandAll()
                    }
                }
            }

            // 3. 一键收起
            Rectangle {
                Layout.fillWidth: true
                implicitWidth: foldRow.implicitWidth + 24
                implicitHeight: 32
                radius: Rin.Theme.currentTheme.appearance.buttonRadius
                color: foldMouse.pressed
                    ? Rin.Theme.currentTheme.colors.subtleTertiaryColor
                    : (foldMouse.containsMouse
                        ? Rin.Theme.currentTheme.colors.subtleSecondaryColor
                        : "transparent")

                Behavior on color { ColorAnimation { duration: 110; easing.type: Easing.OutQuart } }

                RowLayout {
                    id: foldRow
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: 10
                    anchors.rightMargin: 12
                    spacing: 10

                    Rin.IconWidget {
                        icon: "ic_fluent_panel_right_20_regular"
                        size: 15
                        color: Rin.Theme.currentTheme.colors.textColor
                    }

                    Rin.Text {
                        Layout.fillWidth: true
                        typography: Rin.Typography.Body
                        wrapMode: Text.NoWrap
                        text: ctrl.strings["tray.foldAll"] || "一键收起"
                        color: Rin.Theme.currentTheme.colors.textColor
                    }
                }

                MouseArea {
                    id: foldMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        win.visible = false
                        trayHost.foldAll()
                    }
                }
            }

            // 分隔线
            Rectangle {
                Layout.fillWidth: true
                Layout.leftMargin: 6
                Layout.rightMargin: 6
                Layout.topMargin: 2
                Layout.bottomMargin: 2
                implicitHeight: 1
                color: Rin.Theme.currentTheme.colors.dividerBorderColor
            }

            // 4. 重新启动
            Rectangle {
                Layout.fillWidth: true
                implicitWidth: restartRow.implicitWidth + 24
                implicitHeight: 32
                radius: Rin.Theme.currentTheme.appearance.buttonRadius
                color: restartMouse.pressed
                    ? Rin.Theme.currentTheme.colors.subtleTertiaryColor
                    : (restartMouse.containsMouse
                        ? Rin.Theme.currentTheme.colors.subtleSecondaryColor
                        : "transparent")

                Behavior on color { ColorAnimation { duration: 110; easing.type: Easing.OutQuart } }

                RowLayout {
                    id: restartRow
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: 10
                    anchors.rightMargin: 12
                    spacing: 10

                    Rin.IconWidget {
                        icon: "ic_fluent_arrow_sync_20_regular"
                        size: 15
                        color: Rin.Theme.currentTheme.colors.textColor
                    }

                    Rin.Text {
                        Layout.fillWidth: true
                        typography: Rin.Typography.Body
                        wrapMode: Text.NoWrap
                        text: ctrl.strings["tray.restart"] || "重新启动"
                        color: Rin.Theme.currentTheme.colors.textColor
                    }
                }

                MouseArea {
                    id: restartMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        win.visible = false
                        trayHost.restartApp()
                    }
                }
            }

            // 5. 退出程序
            Rectangle {
                Layout.fillWidth: true
                implicitWidth: quitRow.implicitWidth + 24
                implicitHeight: 32
                radius: Rin.Theme.currentTheme.appearance.buttonRadius
                color: quitMouse.pressed
                    ? Rin.Theme.currentTheme.colors.subtleTertiaryColor
                    : (quitMouse.containsMouse
                        ? Rin.Theme.currentTheme.colors.subtleSecondaryColor
                        : "transparent")

                Behavior on color { ColorAnimation { duration: 110; easing.type: Easing.OutQuart } }

                RowLayout {
                    id: quitRow
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: 10
                    anchors.rightMargin: 12
                    spacing: 10

                    Rin.IconWidget {
                        icon: "ic_fluent_arrow_exit_20_regular"
                        size: 15
                        color: Rin.Theme.currentTheme.colors.textColor
                    }

                    Rin.Text {
                        Layout.fillWidth: true
                        typography: Rin.Typography.Body
                        wrapMode: Text.NoWrap
                        text: ctrl.strings["tray.quit"] || "退出程序"
                        color: Rin.Theme.currentTheme.colors.textColor
                    }
                }

                MouseArea {
                    id: quitMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        win.visible = false
                        trayHost.quitApp()
                    }
                }
            }
        }
    }
}
