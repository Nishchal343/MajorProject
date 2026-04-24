// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract LandRegistry {
    
    struct Document {
        string hash;
        uint256 timestamp;
        bool exists;
    }

    // Mapping from document ID (e.g., case ID + filename or just unique string) to Document details
    mapping(string => Document) private documents;

    // Event emitted when a document is registered
    event DocumentRegistered(string docId, string hash, uint256 timestamp);

    /**
     * @dev Stores a document hash on the blockchain. Prevents overwrites.
     * @param docId Unique identifier for the document.
     * @param hash SHA-256 hash of the document.
     */
    function storeDocument(string memory docId, string memory hash) public {
        require(!documents[docId].exists, "Document with this ID already exists. Overwrites not allowed.");
        
        documents[docId] = Document({
            hash: hash,
            timestamp: block.timestamp,
            exists: true
        });

        emit DocumentRegistered(docId, hash, block.timestamp);
    }

    /**
     * @dev Verifies if a given hash matches the stored hash for a document.
     * @param docId Unique identifier for the document.
     * @param hash SHA-256 hash to verify against.
     * @return bool True if authentic (hash matches), False otherwise.
     */
    function verifyDocument(string memory docId, string memory hash) public view returns (bool) {
        if (!documents[docId].exists) {
            return false;
        }
        
        // Compare string hashes by comparing their keccak256 hashes
        return (keccak256(abi.encodePacked(documents[docId].hash)) == keccak256(abi.encodePacked(hash)));
    }

    /**
     * @dev Retrieves the upload timestamp of a registered document.
     * @param docId Unique identifier for the document.
     * @return uint256 Timestamp of when the document was registered.
     */
    function getUploadTime(string memory docId) public view returns (uint256) {
        require(documents[docId].exists, "Document not found.");
        return documents[docId].timestamp;
    }
}
