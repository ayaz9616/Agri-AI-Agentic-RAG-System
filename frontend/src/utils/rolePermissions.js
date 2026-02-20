/**
 * Role-based Permission System
 * For now, all roles have all permissions
 * Later, we can restrict specific features per role
 */

export const ROLES = {
  FARMER: 'farmer',
  OFFICER: 'officer',
  ADMIN: 'admin'
};

export const ROLE_NAMES = {
  farmer: '👨‍🌾 Farmer',
  officer: '👮 Officer',
  admin: '👨‍💼 Admin'
};

export const ROLE_COLORS = {
  farmer: 'bg-green-500',
  officer: 'bg-blue-500',
  admin: 'bg-red-500'
};

/**
 * Check if user has permission for a feature
 * Currently returns true for all roles
 * TODO: Add permission restrictions later
 */
export const hasPermission = (role, permission) => {
  // For now, all users have all permissions
  return true;
};

/**
 * Check if user can access a feature
 * Currently returns true for all roles
 * TODO: Add feature access restrictions later
 */
export const canAccess = (role, feature) => {
  // For now, all users can access all features
  return true;
};

/**
 * Get role display badge info
 */
export const getRoleBadgeInfo = (role) => {
  return {
    name: ROLE_NAMES[role] || role,
    color: ROLE_COLORS[role] || 'bg-gray-500',
    label: role.toUpperCase()
  };
};

// Feature list for future permission restrictions
export const FEATURES = {
  // Chat features
  CHAT_CREATE: 'chat_create',
  CHAT_DELETE: 'chat_delete',
  CHAT_SHARE: 'chat_share',
  
  // Crop features
  CROP_PLAN_CREATE: 'crop_plan_create',
  CROP_PLAN_EDIT: 'crop_plan_edit',
  CROP_PLAN_DELETE: 'crop_plan_delete',
  
  // Disease features
  DISEASE_DETECT: 'disease_detect',
  DISEASE_ESCALATE: 'disease_escalate',
  
  // Admin features
  USER_MANAGE: 'user_manage',
  ROLE_ASSIGN: 'role_assign',
  KNOWLEDGE_BASE_MANAGE: 'knowledge_base_manage'
};

// Permission matrix (for future use)
// When a permission is false, the user won't have access to that feature
export const PERMISSION_MATRIX = {
  farmer: {
    [FEATURES.CHAT_CREATE]: true,
    [FEATURES.CHAT_DELETE]: true,
    [FEATURES.CHAT_SHARE]: false,
    [FEATURES.CROP_PLAN_CREATE]: true,
    [FEATURES.CROP_PLAN_EDIT]: true,
    [FEATURES.CROP_PLAN_DELETE]: true,
    [FEATURES.DISEASE_DETECT]: true,
    [FEATURES.DISEASE_ESCALATE]: false,
    [FEATURES.USER_MANAGE]: false,
    [FEATURES.ROLE_ASSIGN]: false,
    [FEATURES.KNOWLEDGE_BASE_MANAGE]: false
  },
  officer: {
    [FEATURES.CHAT_CREATE]: true,
    [FEATURES.CHAT_DELETE]: true,
    [FEATURES.CHAT_SHARE]: true,
    [FEATURES.CROP_PLAN_CREATE]: true,
    [FEATURES.CROP_PLAN_EDIT]: true,
    [FEATURES.CROP_PLAN_DELETE]: true,
    [FEATURES.DISEASE_DETECT]: true,
    [FEATURES.DISEASE_ESCALATE]: true,
    [FEATURES.USER_MANAGE]: false,
    [FEATURES.ROLE_ASSIGN]: false,
    [FEATURES.KNOWLEDGE_BASE_MANAGE]: true
  },
  admin: {
    [FEATURES.CHAT_CREATE]: true,
    [FEATURES.CHAT_DELETE]: true,
    [FEATURES.CHAT_SHARE]: true,
    [FEATURES.CROP_PLAN_CREATE]: true,
    [FEATURES.CROP_PLAN_EDIT]: true,
    [FEATURES.CROP_PLAN_DELETE]: true,
    [FEATURES.DISEASE_DETECT]: true,
    [FEATURES.DISEASE_ESCALATE]: true,
    [FEATURES.USER_MANAGE]: true,
    [FEATURES.ROLE_ASSIGN]: true,
    [FEATURES.KNOWLEDGE_BASE_MANAGE]: true
  }
};
