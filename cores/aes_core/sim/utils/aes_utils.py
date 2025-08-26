# A bus functional (BFM) model to interact with the AES
# The bfm is inspired by the UVM example at 
# https://github.com/pyuvm/pyuvm/blob/master/examples/TinyALU/tinyalu_utils.py

from pyuvm import Singleton 

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge
from cocotb.queue import QueueEmpty, Queue

sbox = [99, 124, 119, 123, 242, 107, 111, 197, 48, 1, 103, 43, 254, 215, 171, 118, 202, 130, 201, 125, 250, 89, 71, 240, 173, 212, 162, 175, 156, 164, 114, 192, 183, 253, 147, 38, 54, 63, 247, 204, 52, 165, 229, 241, 113, 216, 49, 21, 4, 199, 35, 195, 24, 150, 5, 154, 7, 18, 128, 226, 235, 39, 178, 117, 9, 131, 44, 26, 27, 110, 90, 160, 82, 59, 214, 179, 41, 227, 47, 132, 83, 209, 0, 237, 32, 252, 177, 91, 106, 203, 190, 57, 74, 76, 88, 207, 208, 239, 170, 251, 67, 77, 51, 133, 69, 249, 2, 127, 80, 60, 159, 168, 81, 163, 64, 143, 146, 157, 56, 245, 188, 182, 218, 33, 16, 255, 243, 210, 205, 12, 19, 236, 95, 151, 68, 23, 196, 167, 126, 61, 100, 93, 25, 115, 96, 129, 79, 220, 34, 42, 144, 136, 70, 238, 184, 20, 222, 94, 11, 219, 224, 50, 58, 10, 73, 6, 36, 92, 194, 211, 172, 98, 145, 149, 228, 121, 231, 200, 55, 109, 141, 213, 78, 169, 108, 86, 244, 234, 101, 122, 174, 8, 186, 120, 37, 46, 28, 166, 180, 198, 232, 221, 116, 31, 75, 189, 139, 138, 112, 62, 181, 102, 72, 3, 246, 14, 97, 53, 87, 185, 134, 193, 29, 158, 225, 248, 152, 17, 105, 217, 142, 148, 155, 30, 135, 233, 206, 85, 40, 223, 140, 161, 137, 13, 191, 230, 66, 104, 65, 153, 45, 15, 176, 84, 187, 22]

def aes_predict(data_in, key_in):
    CORENUM = cocotb.top.CORENUM.value
    if CORENUM == 0:
        # test initial round
        expected = data_in ^ key_in
    elif CORENUM == 9:
        #subbytes
        sub = [sbox[(data_in >> (i * 8)) & 0xFF] for i in range(16)]
        #print("Python sub out", [hex(x) for x in sub])
        state = [bin(sub[i])[2:].zfill(8) for i in range(16)]
        shiftrow = state[15]+state[10]+state[5]+state[0]+state[11]+state[6]+state[1]+state[12]+state[7]+state[2]+state[13]+state[8]+state[3]+state[14]+state[9]+state[4]
        expected = int(shiftrow, 2) ^ key_in
    else:
        # test second round
        expected = 0  # Placeholder for other rounds, if needed
        pass
    return expected

class aes_bfm(metaclass=Singleton):
    def __init__(self):
        self.dut = cocotb.top
        self.cipher_driver_q = Queue(maxsize=1) # Driver for AES cipher (data_in, key_in)
        self.cipher_mon_q = Queue(maxsize=0)
        self.res_mon_q = Queue(maxsize=0)

    async def reset(self):
        await RisingEdge(self.dut.clk_i)
        self.dut.rst_ni.value = 0
        self.dut.data_in.value = 0
        self.dut.key_in.value = 0
        await RisingEdge(self.dut.clk_i)
        self.dut.rst_ni.value = 1
        await RisingEdge(self.dut.clk_i)

    async def result_mon(self):
        while True:
            await RisingEdge(self.dut.done_o)
            self.res_mon_q.put_nowait(self.dut.data_out.value)

    async def cipher_mon(self):
        while True:
            await RisingEdge(self.dut.start_i)
            self.cipher_mon_q.put_nowait((self.dut.data_in.value, self.dut.key_in.value))

    async def cipher_driver(self):
        while True:
            self.dut.start_i.value = 0
            self.dut.data_in.value = 0
            self.dut.key_in.value = 0
            while True:
                await RisingEdge(self.dut.clk_i)
                start = self.dut.start_i.value
                done = self.dut.done_o.value
                if not start and not done:
                    try:
                        data_in, key_in = self.cipher_driver_q.get_nowait()
                        self.dut.data_in.value = data_in
                        self.dut.key_in.value = key_in
                        self.dut.start_i.value = 1
                    except QueueEmpty:
                        continue
                elif start:
                    if done:
                        self.dut.start_i.value = 0

    def start_tasks(self):
        cocotb.start_soon(self.cipher_driver())
        cocotb.start_soon(self.cipher_mon())
        cocotb.start_soon(self.result_mon())

    async def get_cipher(self):
        return await self.cipher_mon_q.get()
    
    async def get_result(self):
        return await self.res_mon_q.get()
    
    async def send_cipher(self, data_in, key_in):
        await self.cipher_driver_q.put((data_in, key_in))