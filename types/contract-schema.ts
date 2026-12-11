// Fractal-Neurons/pacta — TypeScript Contract Schema Types
// Deliverable for issue #161: Add TypeScript type definitions for contract schemas
// Generated for: Fractal-Neurons/pacta repository

/**
 * Core contract state enumeration.
 * Maps to on-chain uint8 state values.
 */
export enum ContractState {
  PROPOSED = 0,
  ACTIVE = 1,
  COMPLETED = 2,
  DISPUTED = 3,
  CANCELLED = 4,
  EXPIRED = 5,
}

/**
 * Party role in a contract.
 * Maps to on-chain uint8 role values.
 */
export enum PartyRole {
  INITIATOR = 0,
  COUNTERPARTY = 1,
  ARBITRATOR = 2,
}

/**
 * Payment status for milestones.
 * Maps to on-chain uint8 payment status values.
 */
export enum PaymentStatus {
  PENDING = 0,
  RELEASED = 1,
  REFUNDED = 2,
  DISPUTED = 3,
}

/**
 * Core contract entity.
 * Represents the main Pacta contract structure on-chain.
 */
export interface PactaContract {
  /** Unique contract identifier */
  id: string;
  /** Contract creation timestamp (Unix seconds) */
  createdAt: number;
  /** Contract expiration timestamp (Unix seconds) */
  expiresAt: number;
  /** Current contract state */
  state: ContractState;
  /** Initiating party details */
  initiator: ContractParty;
  /** Counterparty details */
  counterparty: ContractParty;
  /** Payment configuration */
  paymentConfig: PaymentConfig;
  /** Array of contract milestones */
  milestones: Milestone[];
  /** Contract metadata and terms */
  metadata: Record<string, string>;
  /** Contract dispute record (if any) */
  dispute?: Dispute;
}

/**
 * Contract party information.
 * Represents one party in the contract relationship.
 */
export interface ContractParty {
  /** Ethereum address of the party */
  address: string;
  /** Role of the party in this contract */
  role: PartyRole;
  /** Display name or identifier */
  name: string;
  /** Whether party has signed/accepted contract */
  signed: boolean;
  /** Timestamp of signature (Unix seconds) */
  signedAt?: number;
}

/**
 * Payment configuration for contract.
 * Defines payment terms and token details.
 */
export interface PaymentConfig {
  /** Payment token contract address (e.g., USDC) */
  tokenAddress: string;
  /** Total contract value in smallest token units (string to avoid precision loss) */
  totalAmount: string;
  /** Whether payments are in stablecoins */
  isStablecoin: boolean;
  /** Number of decimals for the token */
  decimals: number;
  /** Network/chain identifier */
  chainId: number;
}

/**
 * Contract milestone.
 * Represents a deliverable or payment trigger point.
 */
export interface Milestone {
  /** Unique milestone identifier */
  id: string;
  /** Milestone title or description */
  title: string;
  /** Detailed description of deliverable */
  description: string;
  /** Due date (Unix seconds) */
  dueDate: number;
  /** Payment amount in smallest token units (string to avoid precision loss) */
  paymentAmount: string;
  /** Current payment status */
  paymentStatus: PaymentStatus;
  /** Evidence or proof of completion (URI or hash) */
  completionProof?: string;
  /** Timestamp of completion (Unix seconds) */
  completedAt?: number;
}

/**
 * Contract dispute record.
 * Tracks dispute details if contract enters DISPUTED state.
 */
export interface Dispute {
  /** Unique dispute identifier */
  id: string;
  /** Party who initiated the dispute */
  initiatedBy: string;
  /** Dispute reason/description */
  reason: string;
  /** Evidence supporting the dispute (URI or hash) */
  evidence: string;
  /** Dispute creation timestamp (Unix seconds) */
  createdAt: number;
  /** Arbitrator address assigned to dispute */
  arbitrator?: string;
  /** Dispute resolution (if resolved) */
  resolution?: string;
  /** Arbitrator's ruling timestamp (Unix seconds) */
  resolvedAt?: number;
}

/**
 * Contract event log entry.
 * Immutable record of contract state changes.
 */
export interface ContractEvent {
  /** Unique event identifier */
  id: string;
  /** Contract ID this event belongs to */
  contractId: string;
  /** Event type (created, signed, milestone_completed, payment_released, disputed, resolved, expired) */
  eventType: string;
  /** Party who triggered the event */
  triggeredBy: string;
  /** Event timestamp (Unix seconds) */
  timestamp: number;
  /** Additional event data */
  data: Record<string, unknown>;
}

/**
 * Input structure for creating a new contract.
 * Used when submitting contract creation transactions.
 */
export interface CreateContractInput {
  /** Counterparty Ethereum address */
  counterpartyAddress: string;
  /** Counterparty display name */
  counterpartyName: string;
  /** Contract expiration (Unix seconds from now) */
  expiresIn: number;
  /** Payment token address */
  paymentTokenAddress: string;
  /** Total contract value in smallest token units */
  totalAmount: string;
  /** Array of milestone definitions */
  milestones: Array<{
    title: string;
    description: string;
    dueDate: number;
    paymentAmount: string;
  }>;
  /** Arbitrary metadata key-value pairs */
  metadata?: Record<string, string>;
}

/**
 * API response wrapper.
 * Standard envelope for all Pacta API responses.
 */
export interface PactaApiResponse<T = unknown> {
  /** Whether the request succeeded */
  success: boolean;
  /** Response data payload */
  data?: T;
  /** Error message if unsuccessful */
  error?: string;
  /** HTTP status code */
  statusCode: number;
  /** Response timestamp (Unix seconds) */
  timestamp: number;
}
