-- Example Oracle DDL Script with Sequences
-- This file demonstrates various sequence usage patterns

-- Create sequences
CREATE SEQUENCE seq_customer_id
    START WITH 1000
    INCREMENT BY 1
    NOCACHE
    NOCYCLE;

CREATE SEQUENCE seq_order_id
    START WITH 5000
    INCREMENT BY 1
    CACHE 20;

-- Create table with DEFAULT using sequence
CREATE TABLE customers (
    customer_id NUMBER DEFAULT seq_customer_id.NEXTVAL PRIMARY KEY,
    customer_name VARCHAR2(100) NOT NULL,
    email VARCHAR2(100),
    created_date DATE DEFAULT SYSDATE
);

-- Create orders table
CREATE TABLE orders (
    order_id NUMBER PRIMARY KEY,
    customer_id NUMBER REFERENCES customers(customer_id),
    order_date DATE DEFAULT SYSDATE,
    total_amount NUMBER(10,2)
);

-- INSERT using sequence explicitly
INSERT INTO customers (customer_id, customer_name, email)
VALUES (seq_customer_id.NEXTVAL, 'John Doe', 'john@example.com');

-- INSERT with multiple sequences
INSERT INTO orders (order_id, customer_id, order_date, total_amount)
VALUES (seq_order_id.NEXTVAL, 1001, SYSDATE, 99.99);

-- UPDATE using sequence (less common but valid)
UPDATE orders 
SET order_id = seq_order_id.NEXTVAL 
WHERE order_id IS NULL;

-- Create trigger using sequence
CREATE OR REPLACE TRIGGER trg_customer_id
BEFORE INSERT ON customers
FOR EACH ROW
BEGIN
    IF :new.customer_id IS NULL THEN
        :new.customer_id := seq_customer_id.NEXTVAL;
    END IF;
END;
/

-- Create procedure with sequence (unresolved case)
CREATE OR REPLACE PROCEDURE create_new_customer(
    p_name IN VARCHAR2,
    p_email IN VARCHAR2
) AS
    v_customer_id NUMBER;
BEGIN
    -- This will be flagged as unresolved
    v_customer_id := seq_customer_id.NEXTVAL;
    
    -- Later used in INSERT
    INSERT INTO customers (customer_id, customer_name, email)
    VALUES (v_customer_id, p_name, p_email);
    
    COMMIT;
END;
/

-- Comments should be ignored
-- seq_customer_id.NEXTVAL should not be detected here
/* 
 * This is a multi-line comment
 * seq_order_id.NEXTVAL should also be ignored
 */

