CREATE TABLE IF NOT EXISTS dish_images (
    query_key text PRIMARY KEY,
    image_url text,
    thumb_url text,
    attribution_name text,
    attribution_url text,
    updated_at timestamptz NOT NULL DEFAULT now()
);
