"""Interactive feature picker. The shell installer owns the catalog and installation."""

import argparse
import curses
import os

MODULES, FEATURES, REVIEW = range(3)


def palette():
    if not curses.has_colors():
        return (0, curses.A_BOLD, curses.A_REVERSE, curses.A_REVERSE, curses.A_BOLD)
    # Use the terminal's own background around the two panels.
    colors = [(252, 235), (81, 235), (16, 226), (16, 81), (255, 24)]
    if curses.COLORS < 256:
        colors = [(7, 0), (6, 0), (0, 3), (0, 6), (7, 4)]
    for index, (fg, bg) in enumerate(colors, 1):
        curses.init_pair(index, fg, bg)
    return tuple(curses.color_pair(i) for i in range(1, 6))


def checkbox(keys, selected):
    if selected.issuperset(keys):
        return '[x]'
    return '[-]' if selected.intersection(keys) else '[ ]'


def draw(screen, colors, modules, labels, selected, page, module, feature, review):
    height, width = screen.getmaxyx()
    normal, accent, yellow, focus, active = colors
    _, keys, manual = modules[module]
    wide = width >= 80
    w = min(112, width - 2)
    h = min(21, height - 1)
    left = (width - w) // 2
    top = (height - h) // 2
    padding = 3 if h >= 16 else 2
    first = padding + (3 if h >= 16 else 2)
    footer = h - padding
    rows = footer - first - (0 if wide else 1)
    hits = []

    def write(y, x, text, style=normal):
        screen.addnstr(top + y, left + x, text, w - x, style)

    def panel(x, size, title, entries, cursor, pane):
        start = max(0, min(cursor - rows // 2, len(entries) - rows))
        position = f'{cursor + 1}/{len(entries)}'
        heading = accent | curses.A_BOLD if page == pane else normal | curses.A_BOLD
        write(first - 1, x, ' ' + title, heading)
        write(first - 1, x + size - len(position), position, accent)
        for offset, text in enumerate(entries[start:start + rows]):
            index = start + offset
            style = normal
            if index == cursor:
                style = focus if page == pane else active
            if len(text) > size - 2:
                text = text[:size - 5] + '...'
            write(first + offset, x, f' {text}'.ljust(size), style)
            hits.append((first + offset, x, x + size, pane, index))

    for y in range(h):
        write(y, 0, ' ' * w)
    header = '  Framework 16 Service Pack  '
    write(1 if h >= 12 else 0, (w - len(header)) // 2, header, yellow)
    if page == REVIEW:
        lines = [labels[key] for key in labels if key in selected]
        panel(2, w - 4, 'Review installation', lines, review, REVIEW)
        hint = 'Scroll to review before installing.'
        if 'extensions' in selected:
            hint = 'This replaces the GNOME extension lists.'
    else:
        module_rows = [
            f'{checkbox(group, selected)} {name}'
            for name, group, _ in modules
        ]
        feature_rows = [f'{checkbox([key], selected)} {labels[key]}' for key in keys]
        feature_rows.extend(f'Manual  {name}' for name in manual)
        if wide or page == MODULES:
            panel(2, 32 if wide else w - 4, 'Modules', module_rows, module, MODULES)
        if wide or page == FEATURES:
            x = 37 if wide else 2
            panel(x, w - x - 2, 'Submodules', feature_rows, feature, FEATURES)
        if wide:
            hint = 'Up/Down move   Space toggle   Tab switch pane   A select all'
        else:
            hint = 'Space toggle   Tab submodules   A all'
        if page == FEATURES and feature >= len(keys):
            hint = 'Manual setup in fw16-power-mgmt/README.md'
    write(first - 2, max(1, (w - len(hint)) // 2), hint, accent)
    count = f'{len(selected)} selected'
    if page == FEATURES and feature < len(keys) and not selected:
        count = 'Space selects a feature'
    if w >= 74:
        write(footer, 3, count, accent)
    else:
        write(footer - 1, 2, count, accent)
    buttons = [('Exit (Esc)', 'q')]
    if page != MODULES:
        buttons.append(('Prev (P)', 'p'))
    if page == REVIEW:
        buttons.append(('Install (I)', 'i'))
    else:
        buttons.append(('Next (N)', 'n'))
    x = w - 2
    for label, action in reversed(buttons):
        button = f' {label} '
        x -= len(button)
        style = active if action in ('p', 'q') else focus
        write(footer, x, button, style | curses.A_BOLD)
        hits.append((footer, x, x + len(button), action, None))
        x -= 2

    return left, top, rows, hits


def picker(screen, modules, labels):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    curses.set_escdelay(40)
    curses.mousemask(curses.BUTTON1_CLICKED | curses.BUTTON1_DOUBLE_CLICKED)
    colors = palette()
    selected = set()
    page = MODULES
    module = feature = review = 0

    while True:
        height, width = screen.getmaxyx()
        screen.erase()
        if height < 10 or width < 46:
            if width > 1:
                screen.addnstr(0, 0, 'Resize to 46 x 10 or press Esc to quit.', width - 1)
            if screen.getch() in (27, ord('q'), ord('Q')):
                return []
            continue

        _, keys, manual = modules[module]
        left, top, rows, hits = draw(
            screen, colors, modules, labels, selected, page, module, feature, review
        )
        key = screen.getch()
        if key == curses.KEY_MOUSE:
            try:
                _, mx, my, _, _ = curses.getmouse()
            except curses.error:
                continue
            for y, start, end, target, index in hits:
                if my - top != y or not start <= mx - left < end:
                    continue
                if index is None:
                    key = ord(target)
                elif target == MODULES:
                    module, feature, page = index, 0, MODULES
                    if mx - left - start < 5:
                        key = ord(' ')
                elif target == FEATURES:
                    feature, page, key = index, FEATURES, ord(' ')
                else:
                    review = index
                break

        if key in (27, ord('q'), ord('Q')):
            return []
        if key in (ord('i'), ord('I')) and page == REVIEW:
            return [name for name in labels if name in selected]
        if key in (ord('p'), ord('P'), curses.KEY_LEFT, curses.KEY_BTAB):
            page = max(MODULES, page - 1)
        elif key == 9 and page != REVIEW:
            page = FEATURES if page == MODULES else MODULES
        elif key in (10, 13, curses.KEY_ENTER, ord('n'), ord('N'), curses.KEY_RIGHT):
            if page == MODULES:
                page = FEATURES
            elif page == FEATURES and selected:
                page, review = REVIEW, 0
        elif key in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_PPAGE, curses.KEY_NPAGE):
            step = rows if key in (curses.KEY_PPAGE, curses.KEY_NPAGE) else 1
            if key in (curses.KEY_UP, curses.KEY_PPAGE):
                step = -step
            if page == MODULES:
                module = (module + step) % len(modules)
                feature = 0
            elif page == FEATURES:
                feature = (feature + step) % (len(keys) + len(manual))
            else:
                review = max(0, min(review + step, len(selected) - 1))
        elif page != REVIEW and key in (ord(' '), ord('a'), ord('A')):
            if key != ord(' '):
                group = labels.keys()
            elif page == MODULES:
                group = keys
            elif feature < len(keys):
                group = [keys[feature]]
            else:
                continue
            if selected.issuperset(group):
                selected.difference_update(group)
            else:
                selected.update(group)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--module', nargs='+', action='append', required=True)
    parser.add_argument('--feature', nargs=2, action='append', required=True)
    args = parser.parse_args()
    # Manual entries are visible but have no installer key.
    modules = [
        (title, features.split(), manual)
        for title, features, *manual in args.module
    ]
    choices = curses.wrapper(picker, modules, dict(args.feature))
    with os.fdopen(3, 'w') as result:
        for key in choices:
            print(key, file=result)


if __name__ == '__main__':
    main()
