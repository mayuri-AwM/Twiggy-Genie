ALTER TABLE carts ADD COLUMN preferences_set boolean NOT NULL DEFAULT false;
ALTER TABLE carts ADD COLUMN order_diet text CHECK (order_diet IN ('veg', 'jain', 'eggetarian', 'nonveg'));
ALTER TABLE carts ADD CONSTRAINT cart_order_diet_required CHECK (NOT preferences_set OR order_diet IS NOT NULL);
