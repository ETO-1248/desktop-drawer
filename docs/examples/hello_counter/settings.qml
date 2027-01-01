import QtQuick
import QtQuick.Layouts
import RinUI

// 最小第三方插件总控设置页片段（由 DrawerDetailPage Loader 注入 bridge）
Column {
    id: root
    property var bridge: null
    spacing: 4

    readonly property var s: bridge ? bridge.strings : ({})

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_note_20_regular"
        title: root.s["noteTitle"] || "Display note"
        description: root.s["noteDesc"] || "Shown at the top of the card"

        TextField {
            Layout.preferredWidth: 220
            text: root.bridge ? root.bridge.note : ""
            placeholderText: root.s["notePlaceholder"] || "Enter note"
            onTextEdited: if (root.bridge) root.bridge.setNote(text)
        }
    }
}
