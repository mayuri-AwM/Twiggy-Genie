ALTER TABLE users ADD COLUMN public_eval boolean NOT NULL DEFAULT false;

CREATE TABLE group_orders (
    id uuid PRIMARY KEY,
    host_id uuid NOT NULL REFERENCES users(id),
    name text NOT NULL,
    restaurant_id text NOT NULL REFERENCES restaurants(id),
    budget integer CHECK (budget >= 0),
    version integer NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT now(),
    closed boolean NOT NULL DEFAULT false,
    invite_hash text UNIQUE,
    invite_until timestamptz,
    order_id uuid UNIQUE REFERENCES orders(id)
);
CREATE TABLE group_members (
    group_id uuid REFERENCES group_orders(id) ON DELETE CASCADE,
    user_id uuid REFERENCES users(id),
    seat integer NOT NULL,
    PRIMARY KEY (group_id,user_id),
    UNIQUE (group_id,seat)
);
CREATE INDEX group_members_user ON group_members(user_id);
CREATE TABLE group_items (
    id uuid PRIMARY KEY,
    group_id uuid NOT NULL,
    user_id uuid NOT NULL,
    dish_id text NOT NULL REFERENCES dishes(id),
    quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 999),
    FOREIGN KEY (group_id,user_id) REFERENCES group_members(group_id,user_id),
    UNIQUE (group_id,user_id,dish_id)
);
