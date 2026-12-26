# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Interactive feature picker. The shell installer owns the catalog and installation."""

import argparse
import curses
import json
import os
from pathlib import Path
import sys
import textwrap
import time

DETAILS = json.loads(Path(__file__).with_name('descriptions.json').read_text())

MODULES, FEATURES, REVIEW = range(3)


# The block glyphs are pre-rendered so the installer only needs Python and curses.
TITLE = ('Framework 16 Linux Service Pack',)
BANNERS = [
    (width, height, tuple(Path(__file__).with_name(f'banner-{size}.txt')
                          .read_text(encoding='utf-8').splitlines()))
    for size, width, height in [('large', 133, 29), ('medium', 104, 28), ('small', 78, 23)]
]


def banner_for(width, height, encoding):
    if encoding.lower().replace('-', '') == 'utf8':
        for min_width, min_height, lines in BANNERS:
            if width >= min_width and height >= min_height:
                return lines
    return TITLE


def rainbow():
    if not curses.has_colors() or os.getenv('NO_COLOR'):
        return [(curses.A_BOLD,) * 3]
    if curses.COLORS >= 256 and curses.COLOR_PAIRS >= 64:
        shades = [(93, 135, 183), (63, 105, 147), (33, 75, 153), (39, 81, 159),
                  (44, 87, 159), (48, 85, 158), (83, 120, 157), (118, 155, 193),
                  (190, 191, 229), (220, 227, 230), (214, 221, 229), (208, 215, 223),
                  (203, 210, 224), (197, 205, 218)]
        result = []
        for i, stops in enumerate(shades):
            start = 6 + 3 * i
            for j, fg in enumerate(stops):
                curses.init_pair(start + j, fg, 235)
            result.append(tuple(curses.color_pair(start + j) for j in range(3)))
        return result
    if curses.COLOR_PAIRS < 12:
        return [(curses.A_BOLD,) * 3]
    result = []
    for pair, fg in enumerate((5, 4, 6, 2, 3, 1), 6):
        curses.init_pair(pair, fg, 0)
        style = curses.color_pair(pair)
        result.append((style, style | curses.A_BOLD, curses.A_BOLD | curses.color_pair(1)))
    return result


def paint_banner(screen, lines, styles, top, center, phase):
    width = max(map(len, lines))
    left = center - width // 2
    # Account for the roughly 2:1 aspect ratio of terminal cells.
    extent = width + 3 * (len(lines) - 1)
    peak = 1.15 - phase * 1.3
    for y, line in enumerate(lines):
        for x, char in enumerate(line):
            if char == ' ':
                continue
            position = (x + 3 * y) / extent
            distance = abs(position - peak)
            shade = 2 if distance < .04 else 1 if distance < .09 else 0
            screen.addstr(top + y, left + x, char, styles[int(position * len(styles))][shade])


def palette():
    if not curses.has_colors() or os.getenv('NO_COLOR'):
        return (0, curses.A_BOLD, curses.A_REVERSE, curses.A_BOLD)
    # Use the terminal's own background around the two panels.
    colors = [(252, 235), (81, 235), (16, 81), (255, 24)]
    if curses.COLORS < 256:
        colors = [(7, 0), (6, 0), (0, 6), (7, 4)]
    for index, (fg, bg) in enumerate(colors, 1):
        curses.init_pair(index, fg, bg)
    return tuple(curses.color_pair(i) for i in range(1, 5))


def checkbox(keys, selected):
    if selected.issuperset(keys):
        return '[x]'
    return '[-]' if selected.intersection(keys) else '[ ]'


def draw(screen, colors, modules, labels, selected, page, module, feature, review, hover=None, *, banner=TITLE):
    height, width = screen.getmaxyx()
    normal, accent, focus, active = colors
    _, keys = modules[module]
    wide = width >= 80
    third = width >= 108 and page != REVIEW
    w = min(148 if width >= 108 else 112, width - 2)
    extra = len(banner) - 1
    h = min(24 + extra, height - 1)
    left = (width - w) // 2
    top = (height - h) // 2
    padding = 3 if h >= 16 else 2
    first = padding + (3 if h >= 16 else 2) + extra
    footer = h - padding
    stacked = page != REVIEW and w < 76
    rows = footer - first - int(stacked)
    below = page != REVIEW and not third and height >= 19
    if below:
        rows -= 5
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
            if hover == (pane, index):
                style = active
            elif index == cursor:
                style = focus if page == pane else active
            if len(text) > size - 2:
                text = text[:size - 5] + '...'
            write(first + offset, x, f' {text}'.ljust(size), style)
            hits.append((first + offset, x, x + size, pane, index))

    for y in range(h):
        write(y, 0, ' ' * w)
    if banner == TITLE:
        write(1 if h >= 12 else 0, (w - len(TITLE[0])) // 2, TITLE[0], accent | curses.A_BOLD)
    if page == REVIEW:
        lines = [labels[key] for key in labels if key in selected]
        panel(2, w - 4, 'Review installation', lines, review, REVIEW)
        warnings = ['Dependencies may need sudo']
        if 'panel-replay' in selected:
            warnings.append('GRUB')
        if 'extensions' in selected:
            warnings.append('Extension lists')
        if 'numlock' in selected:
            warnings.append('initramfs')
        hint = ' · '.join(warnings)
        write(first - 2, max(1, (w - len(hint)) // 2), hint, accent)
    else:
        module_rows = [
            f'{checkbox(group, selected)} {name}'
            for name, group in modules
        ]
        feature_rows = [f'{checkbox([key], selected)} {labels[key]}' for key in keys]
        if wide or page == MODULES:
            panel(2, 32 if wide else w - 4, 'Modules', module_rows, module, MODULES)
        if wide or page == FEATURES:
            x = 37 if wide else 2
            panel(x, 36 if third else w - x - 2, 'Submodules', feature_rows, feature, FEATURES)
        if third or below:
            pane, index = hover or (page, module if page == MODULES else feature)
            item = modules[index][0] if pane == MODULES else keys[index]
            dx, dy = (76, first - 1) if third else (2, first + rows)
            span = w - dx - 2
            heading = 'Details' if pane == MODULES else labels[item]
            write(dy, dx, ' ' + textwrap.shorten(heading, span - 1), accent | curses.A_BOLD)
            description = DETAILS.get(item, labels.get(item, item))
            for n, line in enumerate(textwrap.wrap(description, span - 1, max_lines=rows if third else 4)):
                write(dy + 1 + n, dx, ' ' + line)
        # These labels are informational. Only the navigation buttons get hit targets.
        legend = ('Toggle (Space)', 'Pane (Tab)', 'All (A)')
        if w >= 110:
            legend = ('Toggle (Space)', 'Switch pane (Tab)', 'All except driver fixes (A)')
        if 76 <= w < 80:
            legend = ('Set (Space)', 'Pane (Tab)', 'All (A)')
        x = 2
        for label in legend:
            write(footer - int(stacked), x, f' {label} ', active | curses.A_BOLD)
            x += len(label) + 3

    count = f'{len(selected)} selected'
    separator = '·' if screen.encoding.lower().startswith('utf') else '|'
    credit = f'By Jordi Bericat  {separator}  GPL-3.0-or-later'
    if len(credit) + len(count) + 5 > w:
        credit = f'Jordi Bericat {separator} GPLv3+'
    write(h - 1, 2, credit, accent)
    write(h - 1, w - len(count) - 2, count, accent)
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


def picker(screen, modules, labels, opt_in):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    curses.set_escdelay(40)
    clicks = curses.BUTTON1_CLICKED | curses.BUTTON1_DOUBLE_CLICKED
    curses.mousemask(clicks | curses.REPORT_MOUSE_POSITION)
    if sys.stdout.isatty():
        sys.stdout.write('\033[?1003h')
        sys.stdout.flush()
    hover = None
    colors = palette()
    styles = rainbow()
    animate = len(styles) > 1 and not os.getenv('FW16_NO_ANIMATION')
    started = time.monotonic()
    selected = set()
    page = MODULES
    module = feature = review = 0

    while True:
        height, width = screen.getmaxyx()
        screen.erase()
        if height < 10 or width < 46:
            screen.timeout(-1)
            if width > 1:
                screen.addnstr(0, 0, 'Resize to 46 x 10 or press Esc to quit.', width - 1)
            if screen.getch() in (27, ord('q'), ord('Q')):
                return []
            continue

        _, keys = modules[module]
        banner = banner_for(width, height, screen.encoding)
        left, top, rows, hits = draw(
            screen, colors, modules, labels, selected, page, module, feature, review, hover,
            banner=banner
        )
        animated = animate and banner != TITLE
        screen.timeout(80 if animated else -1)
        while True:
            if banner != TITLE:
                phase = ((time.monotonic() - started) / 4.6) % 1 if animated else 0
                paint_banner(screen, banner, styles, top + 1, width // 2, phase)
            key = screen.getch()
            if key != -1:
                break
        hover = None
        if key == curses.KEY_MOUSE:
            try:
                _, mx, my, _, state = curses.getmouse()
            except curses.error:
                continue
            for y, start, end, target, index in hits:
                if my - top != y or not start <= mx - left < end:
                    continue
                if not state & clicks:
                    # Hover previews a row without moving focus or toggling a choice.
                    if target in (MODULES, FEATURES):
                        hover = target, index
                    break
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
                feature = (feature + step) % len(keys)
            else:
                review = max(0, min(review + step, len(selected) - 1))
        elif page != REVIEW and key in (ord(' '), ord('a'), ord('A')):
            if key != ord(' '):
                group = labels.keys() - opt_in
            elif page == MODULES:
                group = keys
            else:
                group = [keys[feature]]
            if selected.issuperset(group):
                selected.difference_update(group)
            else:
                selected.update(group)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--module', nargs=2, action='append', required=True)
    parser.add_argument('--feature', nargs=2, action='append', required=True)
    parser.add_argument('--opt-in', nargs='+', default=[])
    args = parser.parse_args()
    modules = [(title, features.split()) for title, features in args.module]
    # Ask compatible terminals to report motion without a button pressed.
    try:
        choices = curses.wrapper(picker, modules, dict(args.feature), set(args.opt_in))
    finally:
        sys.stdout.write('\033[?1003l')
        sys.stdout.flush()
    with os.fdopen(3, 'w') as result:
        for key in choices:
            print(key, file=result)


if __name__ == '__main__':
    main()
