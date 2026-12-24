CREATE TABLE users (
 id uuid PRIMARY KEY,
 email text UNIQUE,
 password_hash text,
 is_eval_user boolean NOT NULL DEFAULT false,
 created_at timestamptz NOT NULL DEFAULT now(),
 CHECK (is_eval_user OR (email IS NOT NULL AND password_hash IS NOT NULL))
);
CREATE TABLE profiles (
 user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 address text,
 city text NOT NULL,
 lat double precision CHECK (lat BETWEEN -90 AND 90),
 lng double precision CHECK (lng BETWEEN -180 AND 180),
 diet text NOT NULL CHECK (diet IN ('veg', 'jain', 'eggetarian', 'nonveg')),
 allergens jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(allergens) = 'array'),
 default_budget integer CHECK (default_budget >= 0),
 version integer NOT NULL DEFAULT 1 CHECK (version > 0)
);
CREATE TABLE restaurants (
 id text PRIMARY KEY,
 name text NOT NULL,
 city text NOT NULL,
 cuisine text NOT NULL,
 description text NOT NULL,
 lat double precision NOT NULL CHECK (lat BETWEEN -90 AND 90),
 lng double precision NOT NULL CHECK (lng BETWEEN -180 AND 180),
 rating double precision NOT NULL CHECK (rating BETWEEN 0 AND 5),
 open_hours text NOT NULL,
 is_open boolean NOT NULL,
 price_band integer NOT NULL CHECK (price_band BETWEEN 1 AND 4)
);
CREATE INDEX restaurants_city_open_idx ON restaurants(city, is_open);
CREATE TABLE dishes (
 id text PRIMARY KEY,
 restaurant_id text NOT NULL REFERENCES restaurants(id),
 name text NOT NULL,
 veg_type text NOT NULL CHECK (veg_type IN ('veg', 'egg', 'nonveg')),
 jain_friendly boolean NOT NULL,
 spice_level integer NOT NULL CHECK (spice_level BETWEEN 1 AND 5),
 allergens jsonb NOT NULL CHECK (jsonb_typeof(allergens) = 'array'),
 price integer NOT NULL CHECK (price >= 0),
 prep_minutes integer NOT NULL CHECK (prep_minutes >= 0),
 rating double precision NOT NULL CHECK (rating BETWEEN 0 AND 5)
);
CREATE INDEX dishes_restaurant_idx ON dishes(restaurant_id);
CREATE INDEX dishes_name_idx ON dishes(lower(name));
CREATE TABLE carts (
 id uuid PRIMARY KEY,
 user_id uuid NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
 version integer NOT NULL DEFAULT 1 CHECK (version > 0),
 explicit_budget integer CHECK (explicit_budget >= 0),
 updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE (id, user_id)
);
CREATE TABLE cart_items (
 cart_id uuid NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
 dish_id text NOT NULL REFERENCES dishes(id),
 quantity integer NOT NULL CHECK (quantity > 0),
 PRIMARY KEY (cart_id, dish_id)
);
CREATE TABLE order_previews (
 id uuid PRIMARY KEY,
 user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 cart_id uuid NOT NULL,
 cart_version integer NOT NULL,
 profile_version integer NOT NULL,
 total integer NOT NULL CHECK (total >= 0),
 snapshot jsonb NOT NULL,
 snapshot_hash text NOT NULL,
 expires_at timestamptz NOT NULL,
 consumed_at timestamptz,
 confirmation_stage integer NOT NULL DEFAULT 1 CHECK (confirmation_stage IN (1, 2)),
 FOREIGN KEY (cart_id, user_id) REFERENCES carts(id, user_id),
 UNIQUE (id, user_id)
);
CREATE INDEX previews_owner_idx ON order_previews(user_id);
CREATE TABLE orders (
 id uuid PRIMARY KEY,
 user_id uuid NOT NULL REFERENCES users(id),
 restaurant_id text NOT NULL REFERENCES restaurants(id),
 preview_id uuid NOT NULL UNIQUE,
 total integer NOT NULL CHECK (total >= 0),
 status text NOT NULL CHECK (status IN ('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')),
 created_at timestamptz NOT NULL DEFAULT now(),
 ready_at timestamptz NOT NULL,
 delivery_eta timestamptz NOT NULL,
 cancelled_at timestamptz,
 FOREIGN KEY (preview_id, user_id) REFERENCES order_previews(id, user_id)
);
CREATE INDEX orders_owner_created_idx ON orders(user_id, created_at);
CREATE TABLE order_items (
 order_id uuid NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
 dish_id text NOT NULL REFERENCES dishes(id),
 dish_name text NOT NULL,
 quantity integer NOT NULL CHECK (quantity > 0),
 unit_price integer NOT NULL CHECK (unit_price >= 0),
 allergens jsonb NOT NULL CHECK (jsonb_typeof(allergens) = 'array'),
 PRIMARY KEY (order_id, dish_id)
);
CREATE TABLE conversations (
 id uuid PRIMARY KEY,
 user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 pending_preview_id uuid,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (pending_preview_id, user_id) REFERENCES order_previews(id, user_id)
);
CREATE INDEX conversations_owner_idx ON conversations(user_id);
CREATE TABLE messages (
 id uuid PRIMARY KEY,
 conversation_id uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
 role text NOT NULL CHECK (role IN ('user', 'assistant', 'tool', 'system')),
 content text NOT NULL,
 events jsonb NOT NULL DEFAULT '[]',
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX messages_conversation_idx ON messages(conversation_id, created_at);
