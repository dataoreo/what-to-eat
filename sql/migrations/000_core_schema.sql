-- Core recipe and ingredient tables used by the app and ETL loader.
-- Run this before migrations 001 and 002 on a fresh database.

CREATE TABLE IF NOT EXISTS recipes (
    recipe_id VARCHAR(30) COLLATE utf8mb4_unicode_ci NOT NULL,
    recipe_name VARCHAR(255) COLLATE utf8mb4_unicode_ci NOT NULL,
    category VARCHAR(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
    cooking_method VARCHAR(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
    image_url TEXT COLLATE utf8mb4_unicode_ci,
    instructions JSON DEFAULT NULL,
    original_text TEXT COLLATE utf8mb4_unicode_ci,
    nutrition_basis VARCHAR(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
    calories_kcal DECIMAL(10,2) DEFAULT NULL,
    carbohydrates_g DECIMAL(10,2) DEFAULT NULL,
    protein_g DECIMAL(10,2) DEFAULT NULL,
    fat_g DECIMAL(10,2) DEFAULT NULL,
    sodium_mg DECIMAL(10,2) DEFAULT NULL,
    PRIMARY KEY (recipe_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS ingredients (
    ingredient_id INT NOT NULL AUTO_INCREMENT,
    canonical_name VARCHAR(255) COLLATE utf8mb4_unicode_ci NOT NULL,
    PRIMARY KEY (ingredient_id),
    UNIQUE KEY uq_ingredients_canonical_name (canonical_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS recipe_ingredients (
    id INT NOT NULL AUTO_INCREMENT,
    recipe_id VARCHAR(30) COLLATE utf8mb4_unicode_ci NOT NULL,
    ingredient_id INT NOT NULL,
    original_name VARCHAR(255) COLLATE utf8mb4_unicode_ci NOT NULL,
    amount VARCHAR(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
    section VARCHAR(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
    mapping_type VARCHAR(30) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
    PRIMARY KEY (id),
    KEY idx_recipe_ingredients_ingredient_id (ingredient_id),
    KEY idx_recipe_ingredients_recipe_id (recipe_id),
    CONSTRAINT fk_recipe_ingredients_recipe
        FOREIGN KEY (recipe_id) REFERENCES recipes (recipe_id),
    CONSTRAINT fk_recipe_ingredients_ingredient
        FOREIGN KEY (ingredient_id) REFERENCES ingredients (ingredient_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
