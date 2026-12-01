-- Anonymous browser profile and recipe favorites.
-- Run once against the application's MySQL database before enabling these features.

CREATE TABLE IF NOT EXISTS anonymous_users (
    browser_id CHAR(36) COLLATE utf8mb4_unicode_ci NOT NULL,
    pantry_items JSON NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (browser_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS recipe_favorites (
    browser_id CHAR(36) COLLATE utf8mb4_unicode_ci NOT NULL,
    recipe_id VARCHAR(30) COLLATE utf8mb4_unicode_ci NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (browser_id, recipe_id),
    KEY idx_recipe_favorites_recipe_id (recipe_id),
    CONSTRAINT fk_recipe_favorites_browser
        FOREIGN KEY (browser_id) REFERENCES anonymous_users (browser_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_recipe_favorites_recipe
        FOREIGN KEY (recipe_id) REFERENCES recipes (recipe_id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
