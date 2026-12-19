-- Add nutrition fields to an existing recipes table.
USE what_to_eat;

ALTER TABLE recipes
    ADD COLUMN nutrition_basis VARCHAR(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
    ADD COLUMN calories_kcal DECIMAL(10,2) DEFAULT NULL,
    ADD COLUMN carbohydrates_g DECIMAL(10,2) DEFAULT NULL,
    ADD COLUMN protein_g DECIMAL(10,2) DEFAULT NULL,
    ADD COLUMN fat_g DECIMAL(10,2) DEFAULT NULL,
    ADD COLUMN sodium_mg DECIMAL(10,2) DEFAULT NULL;
