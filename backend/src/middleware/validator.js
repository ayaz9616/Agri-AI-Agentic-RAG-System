import { body, validationResult } from 'express-validator';

export const validate = (req, res, next) => {
  const errors = validationResult(req);
  if (!errors.isEmpty()) {
    return res.status(400).json({ errors: errors.array() });
  }
  next();
};

export const registerValidation = [
  body('name').trim().notEmpty().withMessage('Name is required'),
  body('email').isEmail().withMessage('Valid email is required'),
  body('password').isLength({ min: 6 }).withMessage('Password must be at least 6 characters'),
  body('district').optional().trim(),
  validate
];

export const loginValidation = [
  body('email').isEmail().withMessage('Valid email is required'),
  body('password').notEmpty().withMessage('Password is required'),
  validate
];

export const cropValidation = [
  body('cropName').trim().notEmpty().withMessage('Crop name is required'),
  body('plantingDate').isISO8601().withMessage('Valid planting date is required'),
  body('areaAcres').isFloat({ min: 0 }).withMessage('Area must be a positive number'),
  validate
];
