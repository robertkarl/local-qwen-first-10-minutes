from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

def is_prime(n):
    """
    Helper function to check if a number is prime.
    Returns True if prime, False otherwise.
    """
    if n < 2:
        return False
    if n == 2:
        return True
    if n % 2 == 0:
        return False

    # Check odd divisors up to the square root
    for i in range(3, int(n**0.5) + 1, 2):
        if n % i == 0:
            return False
    return True

@app.route('/')
def index():
    """Renders the frontend HTML template."""
    return render_template('index.html')

@app.route('/check', methods=['POST'])
def check_prime():
    """
    Endpoint to check if a number is prime.
    Accepts JSON data with the 'number' key.
    """
    data = request.get_json()

    # Validate input
    if not data or 'number' not in data:
        return jsonify({"error": "Missing number input"}), 400

    try:
        number = int(data['number'])
    except ValueError:
        return jsonify({"error": "Invalid number. Please enter an integer."}), 400

    result = is_prime(number)

    return jsonify({
        "is_prime": result,
        "number": number
    })

if __name__ == '__main__':
    app.run(debug=True)
