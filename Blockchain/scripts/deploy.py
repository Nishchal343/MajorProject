import json
import os
from web3 import Web3
from solcx import compile_standard, install_solc

# Install specific solc version if not present
install_solc("0.8.0")

# 1. Connect to Ganache
RPC_URL = "http://127.0.0.1:7545"
w3 = Web3(Web3.HTTPProvider(RPC_URL))

if not w3.is_connected():
    print(f"Failed to connect to Ganache at {RPC_URL}. Please ensure Ganache is running.")
    exit(1)

print(f"Successfully connected to Ganache at {RPC_URL}")

# Set default account to the first account in Ganache
w3.eth.default_account = w3.eth.accounts[0]

# 2. Read Solidity Source Code
CONTRACT_PATH = os.path.join(os.path.dirname(__file__), "..", "contracts", "LandRegistry.sol")
with open(CONTRACT_PATH, "r") as file:
    land_registry_source = file.read()

# 3. Compile the Contract
print("Compiling smart contract...")
compiled_sol = compile_standard(
    {
        "language": "Solidity",
        "sources": {"LandRegistry.sol": {"content": land_registry_source}},
        "settings": {
            "outputSelection": {
                "*": {
                    "*": ["abi", "metadata", "evm.bytecode", "evm.sourceMap"]
                }
            }
        },
    },
    solc_version="0.8.0",
)

# 4. Extract Bytecode and ABI
bytecode = compiled_sol["contracts"]["LandRegistry.sol"]["LandRegistry"]["evm"]["bytecode"]["object"]
abi = compiled_sol["contracts"]["LandRegistry.sol"]["LandRegistry"]["abi"]

# 5. Save ABI and Bytecode for backend/frontend usage later if needed
build_dir = os.path.join(os.path.dirname(__file__), "..", "build")
os.makedirs(build_dir, exist_ok=True)

with open(os.path.join(build_dir, "LandRegistry_abi.json"), "w") as f:
    json.dump(abi, f, indent=4)
    
print(f"ABI saved to {build_dir}/LandRegistry_abi.json")

# 6. Deploy the Contract
print("Deploying contract to Ganache...")
LandRegistry = w3.eth.contract(abi=abi, bytecode=bytecode)
tx_hash = LandRegistry.constructor().transact()

# Wait for the transaction to be mined
tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

print(f"Contract deployed successfully!")
print(f"Contract Address: {tx_receipt.contractAddress}")

# Save the contract address
with open(os.path.join(build_dir, "contract_address.txt"), "w") as f:
    f.write(tx_receipt.contractAddress)
    
print(f"Contract Address saved to {build_dir}/contract_address.txt")
