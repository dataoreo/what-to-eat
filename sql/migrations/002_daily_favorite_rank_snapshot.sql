-- Stores the latest daily top-five favorite ranking snapshot.
CREATE TABLE IF NOT EXISTS favorite_rank_snapshot (
    rank_position TINYINT UNSIGNED NOT NULL,
    recipe_id VARCHAR(30) COLLATE utf8mb4_unicode_ci NOT NULL,
    favorite_count INT UNSIGNED NOT NULL,
    snapshot_date DATE NOT NULL,
    refreshed_at DATETIME NOT NULL,
    PRIMARY KEY (rank_position),
    UNIQUE KEY uq_favorite_rank_snapshot_recipe (recipe_id),
    CONSTRAINT fk_favorite_rank_snapshot_recipe
        FOREIGN KEY (recipe_id) REFERENCES recipes (recipe_id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
