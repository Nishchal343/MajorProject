// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

/**
 * @title LandRecord
 * @notice Stores document hashes on-chain for land verification.
 *         Only hashes are stored — never full documents.
 *
 * Features:
 *   - Store document hash with case_id and uploader info
 *   - Verify if a hash exists on-chain
 *   - Retrieve record by document hash
 *   - Property transfer tracking (simulated)
 *   - Event emission for audit trail
 */
contract LandRecord {

    // ── Data Structures ──────────────────────────────────────

    struct DocumentRecord {
        string  documentHash;   // SHA-256 hash of the document
        uint256 caseId;         // Associated case ID
        string  uploader;       // Username of the uploader
        uint256 timestamp;      // Block timestamp when stored
        bool    exists;         // Flag to check existence
    }

    struct PropertyTransfer {
        string  propertyId;     // Unique property identifier
        string  fromOwner;      // Previous owner username
        string  toOwner;        // New owner username
        string  documentHash;   // Supporting document hash
        uint256 timestamp;      // Block timestamp of transfer
    }

    // ── State Variables ──────────────────────────────────────

    /// @notice Owner of the contract (deployer)
    address public owner;

    /// @notice Mapping from document hash to its record
    mapping(string => DocumentRecord) private documentRecords;

    /// @notice Array of all stored document hashes (for enumeration)
    string[] private allDocumentHashes;

    /// @notice Array of all property transfers
    PropertyTransfer[] private propertyTransfers;

    /// @notice Total number of documents stored
    uint256 public documentCount;

    /// @notice Total number of property transfers
    uint256 public transferCount;

    // ── Events ───────────────────────────────────────────────

    /// @notice Emitted when a new document hash is stored
    event DocumentStored(
        string indexed documentHash,
        uint256 caseId,
        string uploader,
        uint256 timestamp
    );

    /// @notice Emitted when a property transfer is recorded
    event PropertyTransferred(
        string indexed propertyId,
        string fromOwner,
        string toOwner,
        uint256 timestamp
    );

    // ── Modifiers ────────────────────────────────────────────

    modifier onlyOwner() {
        require(msg.sender == owner, "Only contract owner can call this");
        _;
    }

    // ── Constructor ──────────────────────────────────────────

    constructor() {
        owner = msg.sender;
        documentCount = 0;
        transferCount = 0;
    }

    // ── Document Hash Storage ────────────────────────────────

    /**
     * @notice Store a document hash on the blockchain.
     * @param _documentHash SHA-256 hash of the document
     * @param _caseId       Associated case ID
     * @param _uploader     Username of the uploader
     */
    function storeDocument(
        string memory _documentHash,
        uint256 _caseId,
        string memory _uploader
    ) public onlyOwner {
        // Prevent duplicate storage
        require(
            !documentRecords[_documentHash].exists,
            "Document hash already stored on blockchain"
        );

        documentRecords[_documentHash] = DocumentRecord({
            documentHash: _documentHash,
            caseId: _caseId,
            uploader: _uploader,
            timestamp: block.timestamp,
            exists: true
        });

        allDocumentHashes.push(_documentHash);
        documentCount++;

        emit DocumentStored(_documentHash, _caseId, _uploader, block.timestamp);
    }

    /**
     * @notice Check if a document hash exists on the blockchain.
     * @param _documentHash SHA-256 hash to verify
     * @return True if the hash is stored
     */
    function verifyDocument(string memory _documentHash) public view returns (bool) {
        return documentRecords[_documentHash].exists;
    }

    /**
     * @notice Retrieve the full record for a document hash.
     * @param _documentHash SHA-256 hash to look up
     * @return documentHash, caseId, uploader, timestamp, exists
     */
    function getDocument(string memory _documentHash)
        public view
        returns (string memory, uint256, string memory, uint256, bool)
    {
        DocumentRecord memory record = documentRecords[_documentHash];
        return (
            record.documentHash,
            record.caseId,
            record.uploader,
            record.timestamp,
            record.exists
        );
    }

    // ── Property Transfer Tracking ───────────────────────────

    /**
     * @notice Record a property transfer on the blockchain.
     * @param _propertyId   Unique property identifier
     * @param _fromOwner    Previous owner username
     * @param _toOwner      New owner username
     * @param _documentHash Supporting document hash
     */
    function transferProperty(
        string memory _propertyId,
        string memory _fromOwner,
        string memory _toOwner,
        string memory _documentHash
    ) public onlyOwner {
        propertyTransfers.push(PropertyTransfer({
            propertyId: _propertyId,
            fromOwner: _fromOwner,
            toOwner: _toOwner,
            documentHash: _documentHash,
            timestamp: block.timestamp
        }));

        transferCount++;

        emit PropertyTransferred(_propertyId, _fromOwner, _toOwner, block.timestamp);
    }

    /**
     * @notice Get a property transfer record by index.
     * @param _index Index of the transfer
     * @return propertyId, fromOwner, toOwner, documentHash, timestamp
     */
    function getTransfer(uint256 _index)
        public view
        returns (string memory, string memory, string memory, string memory, uint256)
    {
        require(_index < transferCount, "Transfer index out of bounds");
        PropertyTransfer memory t = propertyTransfers[_index];
        return (t.propertyId, t.fromOwner, t.toOwner, t.documentHash, t.timestamp);
    }
}
