const DEFAULT_DEV_USER_ID = "dev-user-001";
let currentUserId = import.meta.env.VITE_DEV_USER_ID || DEFAULT_DEV_USER_ID;

export const IdentityProvider = {
  /**
   * Returns the user identifier that must be sent as X-User-ID
   * 
   * Current: development identity = X-User-ID
   * Future: authenticated identity -> backend-generated user_id
   */
  getUserId(): string {
    return currentUserId;
  },

  /** Allows developers to switch the dev user for multi-tenant testing */
  setUserId(id: string) {
    currentUserId = id;
  },
};
