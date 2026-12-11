"""Construct the desktop layout and route scroll wheel events by pane."""

import sys
import tkinter as tk
from tkinter import ttk

from anything_plays.systems import SYSTEMS
from anything_plays.ui_bezel import DisplayBezel

class LayoutMixin:
    """Tkinter behavior shared with the main application controller.

    These methods use widgets and state initialized by ``App.__init__``
    and ``LayoutMixin.build``. They are not standalone widgets.
    """

    def open_getting_started(self):
        """Open the optional 3.2 setup launchpad without starting devices."""
        from anything_plays.ui_quickstart import show_quick_start
        return show_quick_start(self)

    def build(self):
        main = ttk.Frame(self.root, padding=18)
        main.pack(fill='both', expand=True)
        heading = ttk.Frame(main)
        heading.pack(fill='x')
        ttk.Label(
            heading, text='Anything Plays', style='Title.TLabel'
        ).pack(side='left')
        ttk.Button(
            heading, text='Get started', command=self.open_getting_started,
            style='Accent.TButton',
        ).pack(side='right', padx=(10, 0))
        theme_row = ttk.Frame(main)
        theme_row.pack(anchor='e', pady=(0, 5))
        ttk.Label(theme_row, text='Theme:').pack(side='left', padx=(0, 6))
        ttk.Combobox(theme_row, textvariable=self.theme_name, state='readonly',
                     values=list(self.THEMES), width=17).pack(side='left')
        self.theme_name.trace_add('write', self.select_theme)
        ttk.Label(main, text='A little world where movement becomes play  •  Camera tracking  •  Classic consoles and optional in-app emulators', style='Subtitle.TLabel').pack(anchor='w', pady=(2, 16))
        body = ttk.Panedwindow(main, orient='horizontal')
        body.pack(fill='both', expand=True)
        # Each pane scrolls independently. Large controls never get clipped by
        # short displays, high DPI scaling, or macOS menu/dock space.
        left_host = ttk.Frame(body)
        right_host = ttk.Frame(body)
        body.add(left_host, weight=3)
        # Give text-heavy controls slightly more room on laptop displays.
        body.add(right_host, weight=4)
        left = self.make_scrollable_pane(left_host)
        right = self.make_scrollable_pane(right_host)

        self._build_camera_panel(left)
        self._build_game_panel(right)
        self._build_tracking_panel(right)
        self._build_safety_panel(right)

    def _build_game_panel(self, right):
        """Console selector, embedded display, and interactive ROM shelf."""
        game = ttk.LabelFrame(
            right, text='02   GAME · LIBRARY & DISPLAY',
            padding=(14, 12, 14, 13),
        )
        game.pack(fill='x', padx=(12, 2), pady=(0, 13))
        system_row = ttk.Frame(game)
        system_row.pack(fill='x', pady=(0, 6))
        ttk.Label(system_row, text='Console', style='Value.TLabel').pack(
            side='left', padx=(0, 10)
        )
        self.system_combo = ttk.Combobox(system_row, textvariable=self.system_key, state='readonly',
                                         values=list(SYSTEMS), width=17)
        self.system_combo.pack(side='left')
        self.system_combo.bind('<<ComboboxSelected>>', self.switch_system)
        self.system_description = ttk.Label(
            game, text=SYSTEMS[self.system_key.get()].title,
            style='Helper.TLabel',
        )
        self.system_description.pack(anchor='w', pady=(1, 10))
        # A software-rendering N64 core can run in the existing game canvas.
        # Keep a clearly labeled RetroArch fallback for experimental hardware.
        self.n64_mode_row = ttk.Frame(game)
        self.n64_mode_toggle = ttk.Checkbutton(
            self.n64_mode_row,
            text='Play N64 in the app (experimental software graphics)',
            variable=self.n64_embedded,
            command=self.switch_n64_backend,
        )
        self.n64_mode_toggle.pack(side='left')
        self.gamecube_mode_row = ttk.Frame(game)
        self.gamecube_mode_toggle = ttk.Checkbutton(
            self.gamecube_mode_row,
            text='Play GameCube in the app (accelerated graphics)',
            variable=self.gamecube_embedded,
            command=self.switch_gamecube_backend,
        )
        self.gamecube_mode_toggle.pack(side='left')
        self.external_setup = ttk.Frame(game)
        self.external_setup_label = ttk.Label(self.external_setup, text='', wraplength=430)
        self.external_setup_label.pack(fill='x', pady=(2, 4))
        external_actions = ttk.Frame(self.external_setup)
        external_actions.pack(fill='x')
        self.external_executable_button = ttk.Button(
            external_actions, text='Locate emulator executable',
            command=self.choose_external_executable)
        self.external_executable_button.pack(side='left', fill='x', expand=True)
        self.external_core_button = ttk.Button(
            external_actions, text='Locate N64 graphics core',
            command=self.choose_external_core)
        # Separate, permanently visible actions. Rescan must never replace Browse.
        rom_actions = ttk.Frame(game)
        rom_actions.pack(fill='x', pady=(0, 5))
        rom_actions.columnconfigure(0, weight=1)
        rom_actions.columnconfigure(1, weight=1)
        ttk.Button(rom_actions, text='Browse ROM Folder', command=self.set_rom_directory,
                   style='Accent.TButton').grid(row=0, column=0, sticky='ew', padx=(0, 4))
        ttk.Button(rom_actions, text='Refresh ROM Library', command=self.populate_inline_library).grid(
            row=0, column=1, sticky='ew', padx=(4, 0))
        ttk.Button(rom_actions, text='Clear selected ROM folder',
                   command=self.clear_rom_directory).grid(
            row=1, column=0, columnspan=2, sticky='ew', pady=(5, 0))
        ttk.Button(game, text='Open game ROM', command=self.load_rom).pack(fill='x', pady=(5, 0))
        display_settings = ttk.LabelFrame(
            game, text='DISPLAY & SOUND', padding=(11, 10),
        )
        display_settings.pack(fill='x', pady=(12, 9))
        view_row = ttk.Frame(display_settings)
        view_row.pack(fill='x', pady=(1, 5))
        ttk.Label(view_row, text='View mode:').pack(side='left', padx=(0, 6))
        view_combo = ttk.Combobox(view_row, textvariable=self.view_mode, state='readonly',
                                  values=['Windowed', 'Borderless', 'Fullscreen', 'Game only'],
                                  width=15)
        view_combo.pack(side='left', padx=(0, 8))
        view_combo.bind('<<ComboboxSelected>>', lambda _: self.set_view_mode())
        self.shortcuts_button = ttk.Button(view_row, text='Game Controls',
                                           command=self.configure_shortcuts)
        self.shortcuts_button.pack(side='right')
        # Keep capture setup discoverable without crowding View mode on small
        # laptops. Its controls open separately from the captured output.
        stream_row = ttk.Frame(display_settings)
        stream_row.pack(fill='x', pady=(0, 4))
        self.stream_mode_button = ttk.Button(
            stream_row, text='Open Stream Mode  ·  OBS capture',
            command=self.open_stream_mode, style='Accent.TButton',
        )
        self.stream_mode_button.pack(fill='x', expand=True)
        # Put audio where the player actually watches the game. Gain applies
        # to ALL native cores, not the host operating system or browser.
        volume_row = ttk.Frame(display_settings)
        volume_row.pack(fill='x', pady=(7, 0))
        ttk.Label(volume_row, text='Game volume').pack(side='left', padx=(0, 8))
        self.volume_slider = ttk.Scale(
            volume_row, from_=0, to=100, orient='horizontal',
            variable=self.volume_percent, command=self.set_game_volume,
        )
        self.volume_slider.pack(side='left', fill='x', expand=True)
        self.volume_slider.bind(
            '<ButtonRelease-1>', lambda _event: self.set_game_volume(save=True)
        )
        self.volume_slider.bind(
            '<KeyRelease>', lambda _event: self.set_game_volume(save=True)
        )
        ttk.Label(volume_row, textvariable=self.volume_label, width=5).pack(
            side='left', padx=(8, 4)
        )
        ttk.Button(
            volume_row, textvariable=self.mute_button_text,
            command=self.toggle_game_mute, style='Compact.TButton',
        ).pack(side='right')
        # Video is generated at normal native speed. Only the expensive
        # GPU->Tk preview copy is rate-limited for smoother GameCube play.
        self.gamecube_preview_row = ttk.Frame(display_settings)
        ttk.Label(
            self.gamecube_preview_row, text='GameCube preview rate',
            style='Value.TLabel',
        ).pack(side='left', fill='x', expand=True)
        self.gamecube_preview_combo = ttk.Combobox(
            self.gamecube_preview_row,
            textvariable=self.gamecube_preview_mode, state='readonly',
            values=['Performance (20 FPS)', 'Balanced (30 FPS)', 'Quality (60 FPS)'],
            width=22,
        )
        self.gamecube_preview_combo.pack(side='right', padx=(8, 0))
        self.gamecube_preview_combo.bind(
            '<<ComboboxSelected>>', self.set_gamecube_preview_mode,
        )
        # A compact gamepad graphic and status belong beside other manual
        # play controls, before maintenance and the large game preview.
        self.build_gamepad_quick_panel(game)
        # Emulator maintenance remains available but no longer crowds out
        # regular game/audio/tracking controls in the main scroll column.
        self.maintenance_expanded = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            game, text='Show emulator maintenance & updates',
            variable=self.maintenance_expanded,
            command=self.toggle_maintenance_panel,
            style='Primary.TCheckbutton',
        ).pack(anchor='w', pady=(4, 1))
        self.maintenance_frame = ttk.Frame(game)
        download_row = ttk.Frame(self.maintenance_frame)
        download_row.pack(fill='x', pady=(8, 0))
        ttk.Label(download_row, text='Emulator status:').pack(side='left')
        ttk.Label(
            download_row, textvariable=self._selected_emulator_status,
            wraplength=370,
        ).pack(side='left', padx=(8, 0), fill='x', expand=True)
        update_row = ttk.Frame(self.maintenance_frame)
        update_row.pack(fill='x', pady=(7, 0))
        ttk.Button(
            update_row, text='Check emulator updates',
            command=self.check_emulator_updates,
            style='Compact.TButton',
        ).pack(side='left')
        ttk.Button(
            update_row, text='Install approved updates',
            command=self.install_emulator_updates,
            style='Compact.TButton',
        ).pack(side='left', padx=(8, 0))
        ttk.Button(
            update_row, text='Restore previous / bundled',
            command=self.restore_bundled_emulator,
            style='Compact.TButton',
        ).pack(side='left', padx=(8, 0))
        ttk.Label(
            self.maintenance_frame, textvariable=self._emulator_update_status,
            wraplength=480,
        ).pack(fill='x', pady=(4, 0))
        # Outer console bezel adds depth without drawing on emulator pixels.
        # Preserve the same Canvas identity, focus ring and event handlers.
        palette = self.THEMES.get(self.theme_name.get(), self.THEMES['Dark'])
        self.game_bezel = DisplayBezel(game, kind='game', palette=palette)
        self.game_bezel.pack(fill='both', expand=True, pady=10)
        self.game_canvas = tk.Canvas(
            self.game_bezel.screen, bg='#0a1a30', height=340,
            highlightthickness=2, borderwidth=0, takefocus=1,
            highlightbackground='#23456f', highlightcolor='#5aa9ff',
        )
        self.game_canvas.pack(fill='both', expand=True)
        self.game_canvas.bind('<Button-1>', self.activate_manual)
        self.game_canvas.bind('<KeyPress>', self.manual_key_down)
        self.game_canvas.bind('<KeyRelease>', self.manual_key_up)
        self.game_canvas.bind('<FocusOut>', self.deactivate_manual)
        self.root.bind_all('<Button-1>', self.deactivate_on_outside_click, add='+')
        self.manual_label = tk.StringVar(value='Click game screen for manual controls · Use Game Controls to view or edit keys')
        self.below_game = ttk.Frame(game)
        self.below_game.pack(fill='x', pady=(0, 6))
        self.library_strip = ttk.Frame(self.below_game)
        self.library_strip.pack(fill='x')
        library_header = ttk.Frame(self.library_strip)
        library_header.pack(fill='x', pady=(0, 5))
        self.library_summary = tk.StringVar(value='ROM LIBRARY · Choose a ROM folder to begin')
        # Navigation gets a dedicated row: shrinking the game pane must never
        # hide or crush Previous / Next behind the library status text.
        ttk.Label(library_header, textvariable=self.library_summary).pack(fill='x')
        search_row = ttk.Frame(self.library_strip)
        search_row.pack(fill='x', pady=(0, 5))
        self.rom_search = tk.StringVar(value='')
        ttk.Label(search_row, text='Find game').pack(side='left')
        ttk.Entry(search_row, textvariable=self.rom_search, width=12).pack(
            side='left', fill='x', expand=True, padx=(6, 5))
        ttk.Button(search_row, text='Clear', style='Compact.TButton',
                   command=lambda: self.rom_search.set('')).pack(side='left', padx=(0, 5))
        self.rom_page_previous = ttk.Button(
            search_row, text='◀ Page', style='Compact.TButton', state='disabled',
            command=lambda: self.change_rom_page(-1))
        self.rom_page_previous.pack(side='left', padx=(0, 3))
        self.rom_page_next = ttk.Button(
            search_row, text='Page ▶', style='Compact.TButton', state='disabled',
            command=lambda: self.change_rom_page(1))
        self.rom_page_next.pack(side='left')
        collection_row = ttk.Frame(self.library_strip)
        collection_row.pack(fill='x', pady=(0, 5))
        self.rom_favorites_only = tk.BooleanVar(value=False)
        ttk.Checkbutton(collection_row, text='Favorites only',
                        variable=self.rom_favorites_only,
                        command=self.on_rom_search_changed).pack(side='left')
        ttk.Button(collection_row, text='Manage favorites…', style='Compact.TButton',
                   command=self.open_rom_favorites).pack(side='right')
        from anything_plays.rom_shelf import ROM_SORT_MODES
        self.rom_sort = tk.StringVar(value=ROM_SORT_MODES[0])
        sort_menu = ttk.Combobox(collection_row, textvariable=self.rom_sort,
                                values=ROM_SORT_MODES, state='readonly', width=14)
        sort_menu.pack(side='left', padx=(6, 0))
        sort_menu.bind('<<ComboboxSelected>>', self.on_rom_search_changed)
        shelf_actions = ttk.Frame(self.library_strip)
        shelf_actions.pack(fill='x', pady=(0, 6))
        shelf_actions.columnconfigure(0, weight=1, uniform='shelf_actions')
        shelf_actions.columnconfigure(1, weight=1, uniform='shelf_actions')
        self.shelf_prev = ttk.Button(shelf_actions, text='◀  Previous', style='Compact.TButton')
        self.shelf_next = ttk.Button(shelf_actions, text='Next  ▶', style='Compact.TButton')
        self.shelf_prev.grid(row=0, column=0, sticky='ew', padx=(0, 3))
        self.shelf_next.grid(row=0, column=1, sticky='ew', padx=(3, 0))
        for button, direction in ((self.shelf_prev, -1), (self.shelf_next, 1)):
            button.bind('<ButtonPress-1>', lambda e, d=direction: self.shelf_button_press(d))
            button.bind('<ButtonRelease-1>', self.shelf_button_release)
            button.bind('<Leave>', self.shelf_button_release)
        self.library_canvas = tk.Canvas(self.library_strip, bg='#10243e', height=155, highlightthickness=0)
        self.library_canvas.pack(fill='x', expand=True)
        self.library_grid = ttk.Frame(self.library_canvas)
        self.library_canvas.create_window((0, 0), window=self.library_grid, anchor='nw')
        self.library_grid.bind('<Configure>', lambda e: self.library_canvas.configure(scrollregion=self.library_canvas.bbox('all')))
        self.root.bind_all('<B1-Motion>', self.shelf_motion, add='+')
        self.root.bind_all('<ButtonRelease-1>', self.shelf_release, add='+')
        self.playing_info = ttk.LabelFrame(
            self.below_game, text='CURRENT GAME SESSION', padding=10,
        )
        self.playing_row = ttk.Frame(self.playing_info)
        self.playing_row.pack(fill='x')
        ttk.Label(
            self.playing_row, textvariable=self.manual_label,
            wraplength=270,
        ).pack(side='left', fill='x', expand=True)
        ttk.Button(
            self.playing_row, text='Unload ROM', command=self.unload_rom,
            style='Danger.TButton',
        ).pack(side='right', padx=(8, 0))
        self.retry_game_button = ttk.Button(
            self.playing_row, text='Restart game',
            command=self.retry_current_rom, style='Compact.TButton',
        )
        self.retry_game_button.pack(side='right', padx=(8, 0))
        ttk.Label(
            self.playing_info, textvariable=self.game_status,
            style='Value.TLabel', wraplength=500,
        ).pack(anchor='w', pady=(9, 2))
        ttk.Label(
            game, text='Embedded emulation · Local inputs only · No global keyboard injection',
            style='Helper.TLabel', wraplength=490,
        ).pack(anchor='w', pady=(2, 6))
        self.rom_search.trace_add('write', self.on_rom_search_changed)
        self.populate_inline_library()


    def toggle_maintenance_panel(self):
        """Keep advanced update tools accessible without overcrowding play."""
        if self.maintenance_expanded.get():
            self.maintenance_frame.pack(fill='x', pady=(2, 10))
        else:
            self.maintenance_frame.pack_forget()

    def make_scrollable_pane(self, host):
        """Create a vertically scrollable column with a visible scrollbar."""
        canvas = tk.Canvas(host, bg='#10243e', highlightthickness=0,
                           borderwidth=0, yscrollincrement=28)
        scrollbar = ttk.Scrollbar(host, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        content = ttk.Frame(canvas)
        window_id = canvas.create_window((0, 0), window=content, anchor='nw')

        def update_region(event=None):
            canvas.configure(scrollregion=canvas.bbox('all'))

        def update_width(event):
            canvas.itemconfigure(window_id, width=event.width)
            update_region()

        content.bind('<Configure>', update_region)
        canvas.bind('<Configure>', update_width)
        # Bind at the root so the wheel works over nested controls, while
        # preserving the ROM shelf's own horizontal wheel interaction.
        if not hasattr(self, '_vertical_panes'):
            self._vertical_panes = []
        self._vertical_panes.append(canvas)
        if len(self._vertical_panes) == 2:
            self.install_panel_scrolling()
        return content

    def install_panel_scrolling(self):
        """Route wheel/trackpad events to the pane beneath the pointer.

        bind_all is needed because Tk child widgets otherwise swallow wheel events.
        Scrollbars remain available; no change to the ROM shelf's drag controls.
        """
        self._wheel_residual = {pane: 0.0 for pane in self._vertical_panes}
        self.root.bind_all('<MouseWheel>', self.on_panel_wheel, add='+')
        self.root.bind_all('<Button-4>', self.on_panel_wheel, add='+')
        self.root.bind_all('<Button-5>', self.on_panel_wheel, add='+')

    def on_panel_wheel(self, event):
        # The event's widget can be a child (including a button or combobox).
        # Locate the panel under the actual pointer instead of using focus.
        try:
            pointer = self.root.winfo_containing(self.root.winfo_pointerx(), self.root.winfo_pointery())
            if pointer is None:
                return
            ancestor = pointer
            pane = None
            while ancestor is not None:
                if ancestor in self._vertical_panes:
                    pane = ancestor
                    break
                ancestor = getattr(ancestor, 'master', None)
            if pane is None:
                return
            # Preserve native wheel behavior for dropdowns and other popups.
            if pointer.winfo_toplevel() != self.root:
                return
            if getattr(event, 'num', None) == 4:
                units = -3
            elif getattr(event, 'num', None) == 5:
                units = 3
            elif sys.platform == 'darwin':
                # macOS trackpads often emit many small deltas; accumulate them.
                units = -float(event.delta)
            else:
                units = -float(event.delta) / 120.0 * 3
            self._wheel_residual[pane] += units
            whole = int(self._wheel_residual[pane])
            if whole:
                pane.yview_scroll(whole, 'units')
                self._wheel_residual[pane] -= whole
                return 'break'
        except (tk.TclError, AttributeError):
            return
