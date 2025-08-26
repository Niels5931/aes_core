# cocotb test using aes bfm from aes_core/sim/utils/aes_utils.py

from cores.aes_core.sim.utils.aes_utils import aes_bfm, aes_predict
from cocotb import cocotb, triggers, clock
import random as pyrandom
import enum
import logging

logger = logging.getLogger("cocotb.aes_test")
logger.setLevel(logging.INFO)

# class to define coverage types
@enum.unique
class aes_coverage(enum.IntEnum):
    """Coverage types for AES"""
    ALL_ZERO = 0
    ALL_ONE = 1
    ALTERNATING = 2
    RANDOM = 3

def data_from_cov(cov):
    """Turn coverage into data
    F.eks: ALL_ZERO -> 0x00000000000000000000000000000000
    """
    if cov == aes_coverage.ALL_ZERO:
        return 0x00000000000000000000000000000000
    elif cov == aes_coverage.ALL_ONE:
        return 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF
    elif cov == aes_coverage.ALTERNATING:
        return 0xAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    elif cov == aes_coverage.RANDOM:
        return pyrandom.getrandbits(128)

def generate_data(key_cov, data_cov):
    """Generate data and key for AES"""
    non_tested_key = [v for v, count in key_cov.items() if count == 0]
    non_tested_data = [v for v, count in data_cov.items() if count == 0]

    if non_tested_key:
        key_choice = pyrandom.choice(non_tested_key)
        key = data_from_cov(key_choice)
        logger.info(f"Using key from coverage: {key_choice.name} -> {key:#034x}")
    else:
        key = pyrandom.getrandbits(128)
        logger.info(f"Using random key: {key:#034x}")

    if non_tested_data:
        data_choice = pyrandom.choice(non_tested_data)
        data = data_from_cov(data_choice)
        logger.info(f"Using data from coverage: {data_choice.name} -> {data:#034x}")
    else:
        data = pyrandom.getrandbits(128)
        logger.info(f"Using random data: {data:#034x}")

    return data, key

def cov_from_data(data):
    """Turn data into coverage
    F.eks: 0x00000000000000000000000000000000 -> ALL_ZERO
    """
    if data == 0x00000000000000000000000000000000:
        return aes_coverage.ALL_ZERO
    elif data == 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF:
        return aes_coverage.ALL_ONE
    elif data == 0xAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA:
        return aes_coverage.ALTERNATING
    else:
        return aes_coverage.RANDOM

@cocotb.test()
async def test_aes_bfm(dut):
    """Test AES BFM"""
    cocotb.start_soon(clock.Clock(dut.clk_i, 10, 'ns').start())
    bfm = aes_bfm()
    await bfm.reset()
    bfm.start_tasks()
    key_cov = {aes_coverage.ALL_ZERO: 0, aes_coverage.ALL_ONE: 0, aes_coverage.ALTERNATING: 0, aes_coverage.RANDOM: 0}
    data_cov = {aes_coverage.ALL_ZERO: 0, aes_coverage.ALL_ONE: 0, aes_coverage.ALTERNATING: 0, aes_coverage.RANDOM: 0}

    while 0 in key_cov.values() or 0 in data_cov.values():
        # remaining coverage
        await triggers.RisingEdge(dut.clk_i)
        data, key = generate_data(key_cov,data_cov)
        await bfm.send_cipher(data, key)
        data_obs,key_obs = await bfm.get_cipher()
        key_cov[cov_from_data(key_obs)] += 1
        data_cov[cov_from_data(data_obs)] += 1
        res = await bfm.get_result()
        assert res == aes_predict(data, key), f"Expected {aes_predict(data, key)}, got {res}"

    logger.info("All coverage points tested:")
    logger.info(f"Key coverage: {key_cov}")
    logger.info(f"Data coverage: {data_cov}")