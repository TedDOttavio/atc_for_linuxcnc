#!/usr/bin/env python3
#MIT License

# Copyright (c) 2023 Kenneth Thompson, https://github.com/KennethThompson
# Expanded the GUI - Ted

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

from enum import StrEnum
from os import path
import time
from PyQt5.QtCore import QCoreApplication
import linuxcnc
s = linuxcnc.stat()
#Ethan Originally this variable s was assigned after the inports,
#   but Kenneth Thompson moved it here on his latest version so I followed that.
#   It strikes me as wrong to have to interlace import links with variable assignments
#   Is that actually neccesary?
#   And what the fuck is up with this 1980's fascination with single letter variables?
#   DOS 6.2 is gone! I'm ready to search/replace s with myLinuxcncStatus

import sys
import hal
_translate = QCoreApplication.translate

#Ethan - I have partial functionality. The gcode funtion M6 is remapped and runs off of
#   the pick up tool button but not the drop drop tool button
#   My original gripe as that the dHAL pin and IR sensor pins have text entries
#   These are not meant to be here. Hard code those into Vertiline-mill.hal or rapidatc-postgui.hal files
#      hal is the Hardware Abstraction Layer. I have opinions that the softare side of these abstractions
#      when connected to the hardware shold be handled in the hal file, bu when connected to prefrences
#      may be handled here in the settings GUI.
#   I have moved the IR sensor pin into the rapidatc-postgui.hal file
#   It looks like the whole goal here is to maintain the HAL pin values that
#   various macros/*.NGC files work with
#   The NGC is gcode... welcome to the 1970's only one variable type (FLOAT) and a set range of variable numbers, no names
#   The o is your subroutines, no functions
#   But there are if then calls and access to the HAL pin variables so the actual tool change routines happen there. and here..
#I feel like this script should be soley for the purpose of calling gcode commands direct, or in the form of NGC files
#especially since I will need to add a tool length probing funtion provided by the Versaprobe add-on
#But... this guy is setting hal pins here. Ok. great to transcribe the settings. not for the physical IR sensor or Dust cover
#I feel like it is odd that these prefrences are not maintained in the Vertiline-mill.ini file
#Perhaps the ini file is not meant to be edited on the fly?
#Trying to apply my opinions and clean up the syntax without understanding python functions and classes well... problem


# Set up logging
from qtvcp import logger
log = logger.getLogger(__name__)

from qtvcp.core import Info, Status, Qhal, Action
from PyQt5 import QtGui

#Ethan - There were four variables assigned here that were not used in this script
#  so now I'm giving this code the side eye for being built patchwork and pieced like a quilt.
#  the original code is in the github link in the about section.
#  Less than a year and the link is dead, but his account has a newer version

INFO = Info()
STATUS = Status()
QHAL = Qhal()
ACTION = Action()

# Set the log level for this module
log.setLevel(logger.DEBUG) # One of DEBUG, INFO, WARNING, ERROR, CRITICAL


class ToolEntry():
    def __init__(self, line:str) -> None:
        self.params, self.comment = line.split(';')
        self.params = self.params.split()
        self.id = self.params[0]
        self.pocket = self.params[1]


class ToolTableReader():
    #ToolTableReader bypasses a bug in LinuxCNC that prevents tool pockets from being identified.

    def __init__(self, tooldb:str) -> None:
        self.tools = []
        self.tooldbpath = tooldb
        self.load_tool_db()

    def load_tool_db(self):
        self.tools.clear()
        file = open(self.tooldbpath, 'r')
        lns = file.readlines()
        for line in lns:
            self.tools.append(ToolEntry(line))

    def get_tool_pocket(self, toolid:int) -> int:
        for tool in self.tools:
            if tool.id == f'T{str(toolid)}':
                return int(tool.pocket[1:])
        return -1

    def get_tools(self) -> dict:
        ret = {}
        for tool in self.tools:
            ret[tool.id] = int(tool.pocket[1:])
        return ret

#Ethan Two classes assigning the same variables makes me twitch.
#   is that sloppy garage coding?
class AtcHalPin(StrEnum):
    SAFE_Z = 'safe_z'
    Z_IR_ENGAGE = 'z_ir_engage'
    NUM_POCKETS = 'num_pockets'
    POCKET_OFFSET = 'pocket_offset'
    FIRST_POCKET_X = 'first_pocket_x'
    FIRST_POCKET_Y = 'first_pocket_y'
    ENGAGE_Z =  'engage_z'
    ENGAGE_Z_DROP_OFFSET = 'engage_z_drop_offset'
    ALIGN_AXIS = 'align_axis'
    IR_STATE = 'ir_state'
    COVER_HAL_DPIN = 'cover_hal_dpin'
    DROP_RATE = 'drop_feed_rate'
    PICKUP_RATE = 'pickup_feed_rate'
    SPINDLE_SPEED_PICKUP = 'spindle_speed_pickup'
    SPINDLE_SPEED_DROP = 'spindle_speed_drop'
    X_MANUAL_CHANGE_POS = 'x_manual_change_pos'
    Y_MANUAL_CHANGE_POS = 'y_manual_change_pos'
    CURRENT_TOOL_POCKET = 'current_tool_pocket'
    IR_ENABLED = 'ir_enabled'
    COVER_ENABLED = 'cover_enabled'
    DUST_COVER_STATE = 'dust_cover_state'

    def __str__(self) -> str:
        return self.value


class ConfigElement(StrEnum):
    ATC_SECTION = 'RAPID_ATC'
    VERSA_PROBE_SECTION = 'VERSA_PROBE_OPTIONS'
    NUM_POCKETS = 'num_pockets'
    POCKET_OFFSET = 'pocket_offset'
    FIRST_POCKET_X = 'first_pocket_x'
    FIRST_POCKET_Y = 'first_pocket_y'
    Z_ENGAGE = 'z_engage'
    Z_ENGAGE_DROP_OFFSET = 'z_engage_drop_offset'
    Z_IR_ENGAGE = 'z_ir_engage'
    COVER_HAL_DPIN = 'cover_hal_dpin'
    IR_STATE = 'ir_state'
    Z_SAFE_CLEARANCE = 'z_safe_clearance'
    X_MANUAL_CHANGE_POS = 'x_manual_change_pos'
    Y_MANUAL_CHANGE_POS = 'y_manual_change_pos'
    ALIGN_AXIS = 'align_axis'
    PICKUP_RATE = 'pickup_rate'
    DROP_RATE = 'drop_rate'
    SPINDLE_SPEED_PICKUP = 'spindle_speed_pickup'
    SPINDLE_SPEED_DROP = 'spindle_speed_drop'
    IR_ENABLED = 'ir_enabled'
    #IR_HAL_DPIN
    COVER_ENABLED = 'cover_enabled'
    VERSA_PROBE_SENSOR_HT = 'ps_probe_height'
    VERSA_BLOCK_HT = 'ps_block_height'

    def __str__(self) -> str:
        return self.value


###################################
# **** HANDLER CLASS SECTION **** #
###################################

class HandlerClass:
    ########################
    # **** INITIALIZE **** #
    ########################

    # widgets allows access to  widgets from the QtVCP files
    # at this point the widgets and hal pins are not instantiated
    def __init__(self, halcomp,widgets,paths):
        self.hal = halcomp
        self.w = widgets
        self.PATHS = paths
        self.iniFile = INFO.INI
        self.machineName = self.iniFile.find('EMC', 'MACHINE')
        self.probeName = self.iniFile.find('PROBE', 'USE_PROBE')
        self.c = hal.component('rapid_atc')
        self.configPath = paths.CONFIGPATH
        self.toolTablePath = path.join(self.configPath, 'tool.tbl')
        self.tooldb = ToolTableReader(tooldb=self.toolTablePath)
        self.currentTool = 0
        self.currentToolPocketNo = 0

    def onTextChanged(self, s:str):
        print(f'Text Changed: {s}')


    ##########################################
    # SPECIAL FUNCTIONS SECTION              #
    ##########################################

    # at this point:
    # the widgets are instantiated.
    # the HAL pins are built but HAL is not set ready
    # This is where you make HAL pins or initialize state of widgets etc
    def initialized__(self):
        log.debug('INIT qtvcp handler')

        if not self.w.MAIN.PREFS_:
            err = "CRITICAL - no preference file found, enable preferences in screenoptions widget"
            log.debug(err)
            print(err)
            return

        if self.w.MAIN.PREFS_:
            # PIN definitions
            self.c.newpin(AtcHalPin.SAFE_Z, hal.HAL_FLOAT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.Z_IR_ENGAGE, hal.HAL_FLOAT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.NUM_POCKETS, hal.HAL_S32, hal.HAL_IN)
            self.c.newpin(AtcHalPin.POCKET_OFFSET, hal.HAL_FLOAT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.FIRST_POCKET_X, hal.HAL_FLOAT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.FIRST_POCKET_Y, hal.HAL_FLOAT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.X_MANUAL_CHANGE_POS, hal.HAL_FLOAT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.Y_MANUAL_CHANGE_POS, hal.HAL_FLOAT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.ENGAGE_Z, hal.HAL_FLOAT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.ENGAGE_Z_DROP_OFFSET, hal.HAL_FLOAT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.ALIGN_AXIS, hal.HAL_BIT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.DROP_RATE, hal.HAL_S32, hal.HAL_IN)
            self.c.newpin(AtcHalPin.PICKUP_RATE, hal.HAL_S32, hal.HAL_IN)
            self.c.newpin(AtcHalPin.SPINDLE_SPEED_PICKUP, hal.HAL_S32, hal.HAL_IN)
            self.c.newpin(AtcHalPin.SPINDLE_SPEED_DROP, hal.HAL_S32, hal.HAL_IN)
            self.c.newpin(AtcHalPin.CURRENT_TOOL_POCKET, hal.HAL_S32, hal.HAL_IN)
            self.c.newpin(AtcHalPin.IR_ENABLED, hal.HAL_BIT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.COVER_ENABLED, hal.HAL_BIT, hal.HAL_IN)
            self.c.newpin(AtcHalPin.IR_STATE, hal.HAL_BIT, hal.HAL_OUT)
            self.c.newpin(AtcHalPin.COVER_HAL_DPIN, hal.HAL_S32, hal.HAL_OUT)
            self.c.newpin(AtcHalPin.DUST_COVER_STATE, hal.HAL_BIT, hal.HAL_OUT)

            # Minimal tool table view, show just the tool number and comments
            myCounter = 2
            while myCounter < 16:
                self.w.tooloffsetview.hideColumn(myCounter)
                myCounter += 1

            # Wire periodic update function
            STATUS.connect('periodic', lambda w: self.updatePeriodic())
            STATUS.connect('general', self.dialog_return)

            #Ethan A lambda and a seperate funtion feels like a sloppy garage.
            #   These buttons have one function: .clicked and everything
            #   they do seems to effect the global variable (Hal pin Values) that
            #   the NGC files pick up... so maybe do what they do on .clicked?

            # UI elements
            self.w.btnPocketOnePosX.clicked.connect(
                lambda: self.setPocketOnePosX()
            )
            self.w.btnPocketOnePosY.clicked.connect(
                lambda: self.setPocketOnePosY()
            )
            self.w.btnToolEngageZ.clicked.connect(
                lambda: self.setToolEngageZ()
            )
            self.w.btnToolDropOffsetZ.clicked.connect(
                lambda: self.setToolDropOffsetZ()
            )
            self.w.btnToolIROffsetZ.clicked.connect(
                lambda: self.setToolIROffsetZ()
            )
            self.w.btnToolSafeClearanceZ.clicked.connect(
                lambda: self.setToolSafeClearanceZ()
            )
            self.w.btnManualChangePosX.clicked.connect(
                lambda: self.setManualChangePosX()
            )
            self.w.btnManualChangePosY.clicked.connect(
                lambda: self.setManualChangePosY()
            )

            self.w.btnAddtooloffsetview.clicked.connect(
                lambda: (self.w.tooloffsetview.add_tool(),\
                    self.w.tooloffsetview.repaint())
            )
            self.w.btnDeletetooloffsetview.clicked.connect(
                lambda:(self.w.tooloffsetview.delete_tools(),\
                self.w.tooloffsetview.repaint())
            )
            self.w.btnDropTool.clicked.connect(
                lambda: self.executeProgram(f'o<_drop_tool> call [{self.currentToolPocketNo}]')
            )
            self.w.btnLoadToolViaATC.clicked.connect(
                lambda: self.loadToolViaATC()
            )
            self.w.btnToggleDustCover.clicked.connect(
                lambda: self.toggleDustCover()
            )
            self.w.btnLoadToolViaM61.clicked.connect(
                lambda: self.loadToolViaM61()
            )
            self.w.btnLoadToolViaM6tn.clicked.connect(
                lambda: self.loadToolViaM6tn()
            )
            self.w.lepocketcount.editingFinished.connect(
                lambda: (self.setpocketcount())
            )
            self.w.btn4pocketcount.clicked.connect(
                lambda: (self.w.lepocketcount.setText(str(4)),
                self.setpocketcount())
            )
            self.w.btn6pocketcount.clicked.connect(
                lambda: (self.w.lepocketcount.setText(str(6)),
                self.setpocketcount())
            )
            self.w.btn8pocketcount.clicked.connect(
                lambda: (self.w.lepocketcount.setText(str(8)),
                self.setpocketcount())
            )
            self.w.lepocketcount.editingFinished.connect(
                lambda: (self.setcolletER())
            )
            self.w.btncolletER11.clicked.connect(
                lambda: (self.w.lecolletER.setText(str(38)),
                self.setcolletER())
            )
            self.w.btncolletER16.clicked.connect(
                lambda: (self.w.lecolletER.setText(str(42)),
                self.setcolletER())
            )
            self.w.btncolletER20.clicked.connect(
                lambda: (self.w.lecolletER.setText(str(45)),
                self.setcolletER())
            )
            self.w.btncolletER20mod.clicked.connect(
                lambda: (self.w.lecolletER.setText(str(50)),
                self.setcolletER())
            )
            self.w.btncolletER25.clicked.connect(
                lambda: (self.w.lecolletER.setText(str(52)),
                self.setcolletER())
            )
            self.w.btncolletER32.clicked.connect(
                lambda: (self.w.lecolletER.setText(str(60)),
                self.setcolletER())
            )

            #Ethan.. do these functions below belong next to the .clicked functions?
            '''
                Collet size: radio buttons for the distance between pockets
            '''
            pocket_offset = self.w.MAIN.PREFS_.getpref(ConfigElement.POCKET_OFFSET, "45", str, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.POCKET_OFFSET} = {pocket_offset}')
            self.c[AtcHalPin.POCKET_OFFSET] = float(pocket_offset)
            self.colletERInput = self.w.lecolletER
            #Ethan - testing this validator in the UI does not change the text to 2 decimals
            # The units are mm, so I believe one decimal place is more than enough.
            # Since there's 11 of these, maybe setValidator can be removed
            # and an INT() type function can be added to the associated btnPocketOnePosX functions
            self.colletERInput.setValidator(
                QtGui.QDoubleValidator(
                    -5000, # bottom
                    5000, # top
                    2, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            self.colletERInput.setText(str(pocket_offset))
            self.colletERInput.editingFinished.connect(
                    lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.POCKET_OFFSET, self.colletERInput.text(), str, ConfigElement.ATC_SECTION),
                    log.debug(f'SETTING {ConfigElement.POCKET_OFFSET} = {self.colletERInput.text()} in preferences'),
                    self.setPinValue( pinName = AtcHalPin.POCKET_OFFSET, pinVal = float(self.colletERInput.text()))))

            '''
                first_pocket_x : X pos of first pocket
            '''
            first_pocket_x = self.w.MAIN.PREFS_.getpref(ConfigElement.FIRST_POCKET_X, "0", str, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.FIRST_POCKET_X} = {first_pocket_x}')
            self.c[AtcHalPin.FIRST_POCKET_X] = float(first_pocket_x)
            self.firstPocketXInput = self.w.lePocketOnePosX
            self.firstPocketXInput.setValidator(
                QtGui.QDoubleValidator(
                    -5000, # bottom
                    5000, # top
                    2, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            self.firstPocketXInput.setText(str(first_pocket_x))
            self.firstPocketXInput.editingFinished.connect(
                    lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.FIRST_POCKET_X, self.firstPocketXInput.text(), str, ConfigElement.ATC_SECTION),
                    log.debug(f'SETTING {ConfigElement.FIRST_POCKET_X} = {self.firstPocketXInput.text()} in preferences'),
                    self.setPinValue( pinName = AtcHalPin.FIRST_POCKET_X, pinVal = float(self.firstPocketXInput.text()))))
            '''
                first_pocket_y : Y pos of first pocket
            '''
            first_pocket_y = self.w.MAIN.PREFS_.getpref(ConfigElement.FIRST_POCKET_Y, "0", str, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.FIRST_POCKET_Y} = {first_pocket_y}')
            self.c[AtcHalPin.FIRST_POCKET_Y] = float(first_pocket_y)
            self.firstPocketYInput = self.w.lePocketOnePosY
            self.firstPocketYInput.setValidator(
                QtGui.QDoubleValidator(
                    -5000, # bottom
                    5000, # top
                    2, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            self.firstPocketYInput.setText(str(first_pocket_y))
            self.firstPocketYInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.FIRST_POCKET_Y, self.firstPocketYInput.text(), str, ConfigElement.ATC_SECTION),
                log.debug(f'SETTING {ConfigElement.FIRST_POCKET_Y} = {self.firstPocketYInput.text()} in preferences'),
                self.setPinValue( pinName = AtcHalPin.FIRST_POCKET_Y, pinVal = float(self.firstPocketYInput.text()))))
            '''
                z_engage : Z engage position
            '''
            z_engage = self.w.MAIN.PREFS_.getpref(ConfigElement.Z_ENGAGE, "0", str, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.Z_ENGAGE} = {z_engage}')
            self.c[AtcHalPin.ENGAGE_Z] = float(z_engage)
            self.ToolEngageZInput = self.w.leToolEngageZ
            self.ToolEngageZInput.setValidator(
                QtGui.QDoubleValidator(
                    -5000, # bottom
                    5000, # top
                    2, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            self.ToolEngageZInput.setText(str(z_engage))
            self.ToolEngageZInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.Z_ENGAGE, self.ToolEngageZInput.text(), str, ConfigElement.ATC_SECTION),
                log.debug(f'SETTING {ConfigElement.Z_ENGAGE} = {self.ToolEngageZInput.text()} in preferences'),
                self.setPinValue( pinName = AtcHalPin.ENGAGE_Z, pinVal = float(self.ToolEngageZInput.text()))))

            '''
                z_engage_drop_offset : Z engage offset position for drops
            '''
            z_engage_drop_offset = self.w.MAIN.PREFS_.getpref(ConfigElement.Z_ENGAGE_DROP_OFFSET, "0", str, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.Z_ENGAGE_DROP_OFFSET} = {z_engage_drop_offset}')
            self.c[AtcHalPin.ENGAGE_Z_DROP_OFFSET] = float(z_engage)
            self.ToolDropOffsetZInput = self.w.leToolDropOffsetZ
            self.ToolDropOffsetZInput.setValidator(
                QtGui.QDoubleValidator(
                    -5000, # bottom
                    5000, # top
                    2, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            self.ToolDropOffsetZInput.setText(str(z_engage_drop_offset))
            self.ToolDropOffsetZInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.Z_ENGAGE, self.ToolDropOffsetZInput.text(), str, ConfigElement.ATC_SECTION),
                log.debug(f'SETTING {ConfigElement.Z_ENGAGE_DROP_OFFSET} = {self.ToolDropOffsetZInput.text()} in preferences'),
                self.setPinValue( pinName = AtcHalPin.ENGAGE_Z_DROP_OFFSET, pinVal = float(self.ToolDropOffsetZInput.text()))))


            '''
                z_ir_engage : Z IR engage position
            '''
            z_ir_engage = self.w.MAIN.PREFS_.getpref(ConfigElement.Z_IR_ENGAGE, "0", str, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.Z_IR_ENGAGE} = {z_ir_engage}')
            self.c[AtcHalPin.Z_IR_ENGAGE] = float(z_ir_engage)
            self.ToolIROffsetZInput = self.w.leToolIROffsetZ
            self.ToolIROffsetZInput.setValidator(
                QtGui.QDoubleValidator(
                    -5000, # bottom
                    5000, # top
                    2, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            self.ToolIROffsetZInput.setText(str(z_ir_engage))
            self.ToolIROffsetZInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.Z_IR_ENGAGE, self.ToolIROffsetZInput.text(), str, ConfigElement.ATC_SECTION),
                log.debug(f'SETTING {ConfigElement.Z_IR_ENGAGE} = {self.ToolIROffsetZInput.text()} in preferences'),
                self.setPinValue( pinName = AtcHalPin.Z_IR_ENGAGE, pinVal = float(self.ToolIROffsetZInput.text()))))

            '''
                z_safe_clearance
            '''
            z_safe_clearance = self.w.MAIN.PREFS_.getpref(ConfigElement.Z_SAFE_CLEARANCE, "0", str, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.Z_SAFE_CLEARANCE} = {z_safe_clearance}')
            self.c[AtcHalPin.SAFE_Z] = float(z_safe_clearance)
            self.ToolSafeClearanceZInput = self.w.leToolSafeClearanceZ
            self.ToolSafeClearanceZInput.setValidator(
                QtGui.QDoubleValidator(
                    -5000, # bottom
                    5000, # top
                    2, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            self.ToolSafeClearanceZInput.setText(z_safe_clearance)
            self.ToolSafeClearanceZInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.Z_SAFE_CLEARANCE, self.ToolSafeClearanceZInput.text(), str, ConfigElement.ATC_SECTION),
                log.debug(f'SETTING {ConfigElement.Z_SAFE_CLEARANCE} = {self.ToolSafeClearanceZInput.text()} in preferences'),
                self.setPinValue( pinName = AtcHalPin.SAFE_Z, pinVal = float(self.ToolSafeClearanceZInput.text()))))

            '''
                cover_hal_dpin
            '''
            cover_hal_dpin = self.w.MAIN.PREFS_.getpref(ConfigElement.COVER_HAL_DPIN, 2, int, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.COVER_HAL_DPIN} = {cover_hal_dpin}')
            self.c[AtcHalPin.COVER_HAL_DPIN] = int(cover_hal_dpin)
            self.coverDPinInput = self.w.leCoverDPinInput
            self.coverDPinInput.setText(str(cover_hal_dpin))
            self.coverDPinInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.COVER_HAL_DPIN, self.coverDPinInput.text(), str, ConfigElement.ATC_SECTION),
                log.debug(f'SETTING {ConfigElement.COVER_HAL_DPIN} = {self.coverDPinInput.text()} in preferences'),
                self.setPinValue( pinName = AtcHalPin.COVER_HAL_DPIN, pinVal = int(self.coverDPinInput.text()))))

            '''
                ir_state
            '''
            ir_state = self.w.MAIN.PREFS_.getpref(ConfigElement.IR_STATE, 0, int, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.IR_STATE} = {ir_state}')
            if self.c[AtcHalPin.IR_STATE] == 0:
                self.w.lblir_state.setText('OFF')
            else:
                self.w.lblir_state.setText('ON')

            '''
                x_manual_change_pos
            '''
            x_manual_change_pos = self.w.MAIN.PREFS_.getpref(ConfigElement.X_MANUAL_CHANGE_POS, "0", str, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.X_MANUAL_CHANGE_POS} = {x_manual_change_pos}')
            self.c[AtcHalPin.X_MANUAL_CHANGE_POS] = float(x_manual_change_pos)
            self.ManualChangePosXInput = self.w.leManualChangePosX
            self.ManualChangePosXInput.setValidator(
                QtGui.QDoubleValidator(
                    -5000, # bottom
                    5000, # top
                    2, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            self.ManualChangePosXInput.setText(str(x_manual_change_pos))
            self.ManualChangePosXInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.X_MANUAL_CHANGE_POS, self.ManualChangePosXInput.text(), str, ConfigElement.ATC_SECTION),
                log.debug(f'SETTING {ConfigElement.X_MANUAL_CHANGE_POS} = {self.ManualChangePosXInput.text()} in preferences'),
                self.setPinValue( pinName = AtcHalPin.X_MANUAL_CHANGE_POS, pinVal = float(self.ManualChangePosXInput.text())
                )
            ))

            '''
                y_manual_change_pos
            '''
            y_manual_change_pos = self.w.MAIN.PREFS_.getpref(ConfigElement.Y_MANUAL_CHANGE_POS, "0", str, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.Y_MANUAL_CHANGE_POS} = {y_manual_change_pos}')
            self.c[AtcHalPin.Y_MANUAL_CHANGE_POS] = float(y_manual_change_pos)
            self.ManualChangePosYInput = self.w.leManualChangePosY
            self.ManualChangePosYInput.setValidator(
                QtGui.QDoubleValidator(
                    -5000, # bottom
                    5000, # top
                    2, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            self.ManualChangePosYInput.setText(str(y_manual_change_pos))
            self.ManualChangePosYInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.Y_MANUAL_CHANGE_POS, self.ManualChangePosYInput.text(), int, ConfigElement.ATC_SECTION),
                log.debug(f'SETTING {ConfigElement.Y_MANUAL_CHANGE_POS} = {self.ManualChangePosYInput.text()} in preferences'),
                self.setPinValue( pinName = AtcHalPin.Y_MANUAL_CHANGE_POS, pinVal = float(self.ManualChangePosYInput.text())
                )
            ))
            '''
                pocket count : radio buttons for the number of tool pockets
            '''
            num_pockets = self.w.MAIN.PREFS_.getpref(ConfigElement.NUM_POCKETS, 4, int, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.NUM_POCKETS} = {num_pockets}')
            self.c[AtcHalPin.NUM_POCKETS] = int(num_pockets)
            self.pocketcountInput = self.w.lepocketcount
            self.pocketcountInput.setText(str(num_pockets))
            self.c[AtcHalPin.NUM_POCKETS] = int(num_pockets)
            self.pocketcountInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.NUM_POCKETS, int(self.pocketcountInput.text()), int, ConfigElement.ATC_SECTION),
                self.setPinValue( pinName = AtcHalPin.NUM_POCKETS, pinVal = int(self.pocketcountInput.text())),
                log.debug(f'SETTING {ConfigElement.NUM_POCKETS} = {self.pocketcountInput.text()} in preferences'))
                )
            self.pocketcountInput.setValidator(
                QtGui.QDoubleValidator(
                    0, # bottom
                    5000, # top
                    0, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))

            '''
                align_axis
            '''
            align_axis = self.w.MAIN.PREFS_.getpref(ConfigElement.ALIGN_AXIS, 'X', str, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.ALIGN_AXIS} = {align_axis}')
            if align_axis.lower() == 'x':
                self.w.btnOnXAxis.setChecked(True)
                self.w.btnOnYAxis.setChecked(False)
                self.c[AtcHalPin.ALIGN_AXIS] = 0
            else:
                self.w.btnOnYAxis.setChecked(True)
                self.w.btnOnXAxis.setChecked(False)
                self.c[AtcHalPin.ALIGN_AXIS] = 1

            self.w.btnOnXAxis.clicked.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.ALIGN_AXIS, 'X', str, ConfigElement.ATC_SECTION),
                    self.w.btnOnXAxis.setEnabled(False),
                    self.w.btnOnYAxis.setEnabled(True),
                    self.w.btnOnYAxis.setChecked(False),
                    self.setPinValue( pinName = AtcHalPin.ALIGN_AXIS, pinVal = 0),
                    log.debug(f'SETTING {ConfigElement.ALIGN_AXIS} = X in preferences'))
                )
            self.w.btnOnYAxis.clicked.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.ALIGN_AXIS, 'Y', str, ConfigElement.ATC_SECTION),
                    self.w.btnOnYAxis.setEnabled(False),
                    self.w.btnOnXAxis.setEnabled(True),
                    self.w.btnOnXAxis.setChecked(False),
                    self.setPinValue( pinName = AtcHalPin.ALIGN_AXIS, pinVal = 1),
                    log.debug(f'SETTING {ConfigElement.ALIGN_AXIS} = Y in preferences'))
                )
            '''
                pickup_rate
            '''
            pickup_rate = self.w.MAIN.PREFS_.getpref(ConfigElement.PICKUP_RATE, 1800, int, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.PICKUP_RATE} = {pickup_rate}')
            self.pickupRateInput = self.w.leSpindlePickUpFeed
            self.pickupRateInput.setText(str(pickup_rate))
            self.c[AtcHalPin.PICKUP_RATE] = int(pickup_rate)
            self.pickupRateInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.PICKUP_RATE, int(self.pickupRateInput.text()), int, ConfigElement.ATC_SECTION),
                self.setPinValue( pinName = AtcHalPin.PICKUP_RATE, pinVal = int(self.pickupRateInput.text())),
                log.debug(f'SETTING {ConfigElement.PICKUP_RATE} = {self.pickupRateInput.text()} in preferences'))
                )

            self.pickupRateInput.setValidator(
                QtGui.QDoubleValidator(
                    0, # bottom
                    5000, # top
                    0, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            '''
                drop_rate
            '''
            drop_rate = self.w.MAIN.PREFS_.getpref(ConfigElement.DROP_RATE, 1800, int, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.DROP_RATE} = {drop_rate}')
            self.dropRateInput = self.w.leSpindleDropFeed
            self.dropRateInput.setText(str(drop_rate))
            self.c[AtcHalPin.DROP_RATE] = int(drop_rate)
            self.dropRateInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.DROP_RATE, int(self.dropRateInput.text()), int, ConfigElement.ATC_SECTION),
                self.setPinValue( pinName = AtcHalPin.DROP_RATE, pinVal = int(self.dropRateInput.text())),
                log.debug(f'SETTING {ConfigElement.DROP_RATE} = {self.dropRateInput.text()} in preferences')))

            self.dropRateInput.setValidator(
                QtGui.QDoubleValidator(
                    0, # bottom
                    5000, # top
                    0, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            '''
                spindle_speed_pickup
            '''
            spindle_speed_pickup = self.w.MAIN.PREFS_.getpref(ConfigElement.SPINDLE_SPEED_PICKUP, 1500, int, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.SPINDLE_SPEED_PICKUP} = {spindle_speed_pickup}')
            self.spindleSpeedInput = self.w.leSpindlePickupUpRPM
            self.spindleSpeedInput.setText(str(spindle_speed_pickup))
            self.c[AtcHalPin.SPINDLE_SPEED_PICKUP] = int(spindle_speed_pickup)
            self.spindleSpeedInput.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.SPINDLE_SPEED_PICKUP, int(self.spindleSpeedInput.text()), int, ConfigElement.ATC_SECTION),
                self.setPinValue( pinName = AtcHalPin.SPINDLE_SPEED_PICKUP, pinVal = int(self.spindleSpeedInput.text())),
                log.debug(f'SETTING {ConfigElement.SPINDLE_SPEED_PICKUP} = {self.spindleSpeedInput.text()} in preferences'))
                )
            self.spindleSpeedInput.setValidator(
                QtGui.QDoubleValidator(
                    0, # bottom
                    5000, # top
                    0, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            '''
                spindle speed drop
            '''
            spindle_speed_drop = self.w.MAIN.PREFS_.getpref(ConfigElement.SPINDLE_SPEED_DROP, 1500, int, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.SPINDLE_SPEED_DROP} = {spindle_speed_drop}')
            self.spindleSpeedInputDrop = self.w.leSpindleDropRPM
            self.spindleSpeedInputDrop.setText(str(spindle_speed_drop))
            self.c[AtcHalPin.SPINDLE_SPEED_DROP] = int(spindle_speed_drop)
            self.spindleSpeedInputDrop.editingFinished.connect(
                lambda: (self.w.MAIN.PREFS_.putpref(ConfigElement.SPINDLE_SPEED_DROP, int(self.spindleSpeedInputDrop.text()), int, ConfigElement.ATC_SECTION),
                self.setPinValue( pinName = AtcHalPin.SPINDLE_SPEED_DROP, pinVal = int(self.spindleSpeedInputDrop.text())),
                log.debug(f'SETTING {ConfigElement.SPINDLE_SPEED_DROP} = {self.spindleSpeedInputDrop.text()} in preferences'))
                )
            self.spindleSpeedInputDrop.setValidator(
                QtGui.QDoubleValidator(
                    0, # bottom
                    5000, # top
                    0, # decimals
                    notation=QtGui.QDoubleValidator.StandardNotation
                ))
            '''
                ir_enabled
            '''
            ir_enabled = self.w.MAIN.PREFS_.getpref(ConfigElement.IR_ENABLED, True, bool, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.IR_ENABLED} = {ir_enabled}')
            self.irEnabledInput = self.w.btnIR_enabled
            self.irEnabledInput.setChecked(ir_enabled)
            self.setIREnabled(ir_enabled)
            self.w.btnIR_enabled.clicked.connect(
                lambda: ( self.setIREnabled(self.w.btnIR_enabled.isChecked()))
            )

            cover_enabled = self.w.MAIN.PREFS_.getpref(ConfigElement.COVER_ENABLED, True, bool, ConfigElement.ATC_SECTION)
            log.debug(f'{ConfigElement.COVER_ENABLED} = {cover_enabled}')
            self.coverEnabledInput = self.w.btnCoverEnabled
            self.coverEnabledInput.setChecked(cover_enabled)
            self.setCoverEnabled(cover_enabled)
            self.w.btnCoverEnabled.clicked.connect(
                lambda: ( self.setCoverEnabled(self.w.btnCoverEnabled.isChecked()))
            )

            if self.probeName is not None and self.probeName.lower() == 'versaprobe':
                self.w.gbVersaProbe.setVisible(True)
                #align_axis = self.w.MAIN.PREFS_.getpref(ConfigElement.ALIGN_AXIS, 'X', str, ConfigElement.ATC_SECTION)
                probe_ht = self.w.MAIN.PREFS_.getpref(ConfigElement.VERSA_PROBE_SENSOR_HT, "0", str, ConfigElement.VERSA_PROBE_SECTION)#QHAL.getvalue('qtversaprobe.probeheight')
                block_ht = self.w.MAIN.PREFS_.getpref(ConfigElement.VERSA_BLOCK_HT, "0", str, ConfigElement.VERSA_PROBE_SECTION)#QHAL.getvalue('qtversaprobe.blockheight')
                log.debug(f'probe_ht = {probe_ht}')
                log.debug(f'block_ht = {block_ht}')
                self.probeHTInput = self.w.leSensorHT
                self.probeHTInput.setText(probe_ht)
                self.probeHTInput.setValidator(
                    QtGui.QDoubleValidator(
                        -5000, # bottom
                        5000, # top
                        2, # decimals
                        notation=QtGui.QDoubleValidator.StandardNotation
                    ))

                self.blockHTInput = self.w.leBlockHT
                self.blockHTInput.setText(block_ht)
                self.blockHTInput.setReadOnly(True)
                self.blockHTInput.setValidator(
                    QtGui.QDoubleValidator(
                        -5000, # bottom
                        5000, # top
                        2, # decimals
                        notation=QtGui.QDoubleValidator.StandardNotation
                    ))

            self.c.ready()

    #######################
    # CALLBACKS FROM FORM #
    #######################
    def executeProgram(self, s:str):
        command = linuxcnc.command()
        command.mode(linuxcnc.MODE_MDI)
        command.wait_complete()
        command.mdi(s)
        command.wait_complete()

    def ok_for_mdi(self):
        s.poll()
        return not s.estop and s.enabled and (s.homed.count(1) == s.joints) and (s.interp_state == linuxcnc.INTERP_IDLE)

    def setPinValue(self, pinName:str, pinVal):
        self.c[pinName] = pinVal

    def setIREnabled(self, b:bool):
        if b == True:
            self.setPinValue(pinName=AtcHalPin.IR_ENABLED, pinVal=1)
        else:
            self.setPinValue(pinName=AtcHalPin.IR_ENABLED, pinVal=0)
        self.w.MAIN.PREFS_.putpref(ConfigElement.IR_ENABLED, b, bool, ConfigElement.ATC_SECTION)
        self.w.btnIR_enabled.setChecked(b)

    def setCoverEnabled(self, b:bool):
        if b == True:
            self.setPinValue(pinName=AtcHalPin.COVER_ENABLED, pinVal=1)
        else:
            self.setPinValue(pinName=AtcHalPin.COVER_ENABLED, pinVal=0)
        self.w.MAIN.PREFS_.putpref(ConfigElement.COVER_ENABLED, b, bool, ConfigElement.ATC_SECTION)
        self.w.btnCoverEnabled.setChecked(b)

    def toggleDustCover(self):
        cover_state = QHAL.getvalue(f'motion.digital-out-0{self.coverDPinInput.text()}')
        if cover_state == False:
            self.executeProgram('o<_dust_cover_op> call [1]')
        else:
            self.executeProgram('o<_dust_cover_op> call [0]')

    def dialog_return(self, w, message):
        rtn = message.get('RETURN')
        name = message.get('NAME')
        tool_loaded_code = bool(message.get('ID') == '_toolloaded_')
        print(f'message = {message}')

        if tool_loaded_code and rtn == True:
            print(f'tool_loaded_code = {tool_loaded_code}')
            print(f'rtn = {rtn}')
            self.loadToolViaM61()
            t = self.getSelectedToolFromTable()
            print(f't = {t}')
            ACTION.CALL_MDI_WAIT( f"M6 T{t[0]}" )
            time.sleep(1)
            self.executeProgram(f'o<_auto_probe_tool> call [{t[0]}] [{t[0]}] [{self.c[AtcHalPin.CURRENT_TOOL_POCKET]}] [{self.c[AtcHalPin.CURRENT_TOOL_POCKET]}]')

    def toggleAllHomed(self, w, data):
        print(f'toggleAllHomed = {data}')
        pass

    def updatePeriodic(self):
        try:
            homed = QHAL.getvalue('motion.is-all-homed')
            machine_on = QHAL.getvalue('halui.machine.is-on')
            #ir_stat = QHAL.getvalue(f'motion.digital-in-0{int(self.irDPinInput.text())}')  Ted: removed the line edit in qt designer
            ir_stat = QHAL.getvalue(f'motion.digital-in-00')

            if self.probeName is not None and self.probeName.lower() == 'versaprobe':
                block_ht = QHAL.getvalue(f'qtversaprobe.blockheight')
                self.blockHTInput.setText(str(block_ht))
                probe_ht = QHAL.getvalue(f'qtversaprobe.probeheight')
                self.probeHTInput.setText(str(probe_ht))

            self.w.gbToolActions.setEnabled((homed & machine_on))
            self.w.gbMacros.setEnabled((homed & machine_on))
            self.w.lblMachineOnNotice.setVisible(not (homed & machine_on))

            if not self.ok_for_mdi():
                return
            if s.tool_in_spindle == 0 and self.currentTool != 0:
                self.w.lblToolNo.setText('EMPTY')
                self.w.lblToolNoL.setText('EMPTY')
                self.currentTool = 0
                self.currentToolPocketNo = 0
                self.setPinValue(pinName=AtcHalPin.CURRENT_TOOL_POCKET, pinVal=0)
                #if homed and machine_on:
                ACTION.CALL_MDI_WAIT( f"M68 E0 Q0" )
                self.w.lblToolPocket.setText('NONE')
                self.w.btnDropTool.setEnabled(False)
                self.w.btnPickupTool.setEnabled(True)
            else:
                if s.interp_state == linuxcnc.INTERP_IDLE and s.tool_in_spindle != self.currentTool and machine_on and homed:
                    print(f'Tool change detected. Current tool = {self.currentTool}, new tool = {s.tool_in_spindle}')
                    self.currentTool = s.tool_in_spindle
                    self.w.lblToolNo.setText(str(s.tool_in_spindle))
                    self.w.lblToolNoL.setText(str(s.tool_in_spindle))
                    self.tooldb.load_tool_db() # force a reload to catch any changes

                    p = self.getToolPocketByIndex(s.tool_in_spindle)
                    print(f'Tool lookup returned pocket = {p} for tool {s.tool_in_spindle}')
                    self.currentToolPocketNo = p

                    ACTION.CALL_MDI_WAIT( f"M68 E0 Q{p}" )
                    self.w.lblToolPocket.setText(str(p))
                    self.w.btnDropTool.setEnabled(True)
                    self.w.btnPickupTool.setEnabled(False)
        except Exception as ex:
            print(ex)
            pass

    def loadToolViaM61(self):
        t = self.getSelectedToolFromTable()
        if len(t) > 0:
            self.executeProgram(f'M61 Q{t[0]}')
            self.w.tooloffsetview.repaint()
            cmd = linuxcnc.command()
            cmd.load_tool_table()

    def loadToolViaM6tn(self):
        t = self.getSelectedToolFromTable()
        if len(t) == 0:
            return
        # Make sure that the mode is set to MDI
        ACTION.CALL_MDI_WAIT( f"G90" )
        ACTION.CALL_MDI_WAIT( f"G53 G0 Z{self.c[AtcHalPin.SAFE_Z]}" )
        ACTION.CALL_MDI_WAIT( f"G53 G0 X[{self.c[AtcHalPin.X_MANUAL_CHANGE_POS]}] Y[{self.c[AtcHalPin.Y_MANUAL_CHANGE_POS]}]")

        info = _translate("HandlerClass",f"Load Tool #{t[0]} into the spindle. Then, press OK to continue, or Cancel to abort.")
        mess = {'NAME':'MESSAGE', 'ID':'_toolloaded_', 'MESSAGE':'LOAD TOOL', 'MORE':info, 'TYPE':'OKCANCEL'}
        ACTION.CALL_DIALOG(mess)

    def loadToolViaATC(self):
        t = self.getSelectedToolFromTable()
        if len(t) > 0:
            p = self.getToolPocketByIndex(t[0])
            self.executeProgram(f'o<_pickup_tool> call [{p}] [{t[0]}]')

    def getSelectedToolFromTable(self):
        tool = self.w.tooloffsetview.get_checked_list()
        return tool

    def setpocketcount(self):
        pocket_count = int(self.w.lepocketcount.text())
        log.debug(f'SETTING {ConfigElement.NUM_POCKETS} = {pocket_count} in preferences')
        self.setPinValue( pinName = AtcHalPin.NUM_POCKETS, pinVal = float(self.w.lepocketcount.text()))

        self.w.btn4pocketcount.setChecked(False)
        self.w.btn6pocketcount.setChecked(False)
        self.w.btn8pocketcount.setChecked(False)

        match pocket_count:
            case 4:
                self.w.btn4pocketcount.setChecked(True)
            case 6:
                self.w.btn6pocketcount.setChecked(True)
            case 8:
                self.w.btn8pocketcount.setChecked(True)


    def setcolletER(self):
        pocket_offset = int(self.w.lecolletER.text())
        log.debug(f'SETTING {ConfigElement.POCKET_OFFSET} = {pocket_offset} in preferences')
        self.setPinValue( pinName = AtcHalPin.POCKET_OFFSET, pinVal = float(self.w.lecolletER.text()))

        self.w.btncolletER11.setChecked(False)
        self.w.btncolletER16.setChecked(False)
        self.w.btncolletER20.setChecked(False)
        self.w.btncolletER20mod.setChecked(False)
        self.w.btncolletER25.setChecked(False)
        self.w.btncolletER32.setChecked(False)

        match pocket_offset:
            case 38:
                self.w.btncolletER11.setEnabled(True)
                self.w.btncolletER11.setChecked(True)
            case 42:
                self.w.btncolletER16.setEnabled(True)
                self.w.btncolletER16.setChecked(True)
            case 45:
                self.w.btncolletER20.setEnabled(True)
                self.w.btncolletER20.setChecked(True)
            case 50:
                self.w.btncolletER20mod.setEnabled(True)
                self.w.btncolletER20mod.setChecked(True)
            case 52:
                self.w.btncolletER25.setEnabled(True)
                self.w.btncolletER25.setChecked(True)
            case 60:
                self.w.btncolletER32.setEnabled(True)
                self.w.btncolletER32.setChecked(True)


    def setPocketOnePosX(self):
        s.poll()
        x_pos = round(s.position[0], 3)
        self.w.MAIN.PREFS_.putpref(ConfigElement.FIRST_POCKET_X, str(x_pos), str, ConfigElement.ATC_SECTION)
        self.firstPocketXInput.setText(str(x_pos))

    def setPocketOnePosY(self):
        s.poll()
        y_pos = round(s.position[1], 3)
        self.w.MAIN.PREFS_.putpref(ConfigElement.FIRST_POCKET_Y, str(y_pos), str, ConfigElement.ATC_SECTION)
        self.firstPocketYInput.setText(str(y_pos))

    def setToolEngageZ(self):
        s.poll()
        z_pos = round(s.position[2], 3)
        self.w.MAIN.PREFS_.putpref(ConfigElement.Z_ENGAGE, str(z_pos), str, ConfigElement.ATC_SECTION)
        self.ToolEngageZInput.setText(str(z_pos))

    def setToolDropOffsetZ(self):
        s.poll()
        dz_pos = round(s.position[2], 3)
        self.w.MAIN.PREFS_.putpref(ConfigElement.Z_ENGAGE_DROP_OFFSET, str(dz_pos), str, ConfigElement.ATC_SECTION)
        self.ToolDropOffsetZInput.setText(str(dz_pos))

    def setToolIROffsetZ(self):
        s.poll()
        iz_pos = round(s.position[2], 3)
        self.w.MAIN.PREFS_.putpref(ConfigElement.Z_IR_ENGAGE, str(iz_pos), str, ConfigElement.ATC_SECTION)
        self.ToolIROffsetZInput.setText(str(iz_pos))

    def setToolSafeClearanceZ(self):
        s.poll()
        sz_pos = round(s.position[2], 3)
        self.w.MAIN.PREFS_.putpref(ConfigElement.Z_SAFE_CLEARANCE, str(sz_pos), str, ConfigElement.ATC_SECTION)
        self.ToolSafeClearanceZInput.setText(str(sz_pos))

    def setManualChangePosX(self):
        s.poll()
        mx_pos = round(s.position[0], 3)
        self.w.MAIN.PREFS_.putpref(ConfigElement.X_MANUAL_CHANGE_POS, str(mx_pos), str, ConfigElement.ATC_SECTION)
        self.ManualChangePosXInput.setText(str(mx_pos))

    def setManualChangePosY(self):
        s.poll()
        my_pos = round(s.position[1], 3)
        self.w.MAIN.PREFS_.putpref(ConfigElement.Y_MANUAL_CHANGE_POS, str(my_pos), str, ConfigElement.ATC_SECTION)
        self.ManualChangePosYInput.setText(str(my_pos))

    def setbtncollet(self):
        self.w.MAIN.PREFS_.putpref(ConfigElement.POCKET_OFFSET, pocket_offset, int, ConfigElement.ATC_SECTION)
        log.debug(f'SETTING {ConfigElement.POCKET_OFFSET} = {pocket_offset} in preferences')
        self.setPinValue( pinName = AtcHalPin.POCKET_OFFSET, pinVal = pocket_offset)

    def isMachineMetric(self) -> bool:
        return INFO.MACHINE_IS_METRIC

    ##############################
    # required class boiler code #
    ##############################
    def closing_cleanup__(self):
        #print('***CLOSE***', self.w.belt_1.isChecked())
        log.debug(f'Calling cleanup for shutdown..')
        self.c.exit() # Call Component's exist function per https://linuxcnc.org/docs/html/hal/halmodule.html
        if self.w.MAIN.PREFS_:
            pass

    def __getitem__(self, item):
        return getattr(self, item)
    def __setitem__(self, item, value):
        return setattr(self, item, value)

    def getToolPocketByIndex(self, index):
        return self.tooldb.get_tool_pocket(toolid=index)

################################
# required handler boiler code #
################################

def get_handlers(halcomp,widgets,paths):
     return [HandlerClass(halcomp,widgets,paths)]
