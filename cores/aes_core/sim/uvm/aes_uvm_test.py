from pyuvm import *
from cocotb import clock, triggers
import pyuvm

from cores.aes_core.sim.utils.aes_utils import aes_bfm, aes_predict

import random as pyrandom
import enum
import logging

logger = logging.getLogger("cocotb.aes_test")
logger.setLevel(logging.INFO)

@enum.unique
class aes_coverage(enum.IntEnum):
    """Coverage types for AES"""
    ALL_ZERO = 0
    ALL_ONE = 1
    ALTERNATING = 2
    RANDOM = 3


class base_tester():

    def get_inputs(self):
        # pass since template
        pass

    async def execute(self):
        self.bfm = aes_bfm()
        data, key = self.get_inputs()
        logger.info(f"Testing data: {data:#034x} with key: {key:#034x}")
        await self.bfm.send_cipher(data, key)

class rand_tester(base_tester):
    def get_inputs(self):
        data = pyrandom.getrandbits(128)
        key = pyrandom.getrandbits(128)
        return data, key

class base_test(uvm_test):
    async def run_phase(self):
        self.raise_objection()
        dut = cocotb.top
        cocotb.start_soon(clock.Clock(dut.clk_i, 10, 'ns').start())
        bfm = aes_bfm()
        logger.info("Resetting DUT")
        await bfm.reset()
        logger.info("Starting BFM tasks")
        bfm.start_tasks()
        await self.tester.execute()
        self.drop_objection()

@pyuvm.test()
class aes_rand_test(base_test):
    def build_phase(self):
        self.tester = rand_tester()