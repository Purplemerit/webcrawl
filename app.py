"""
Flask Web UI for Competitor Discovery Agent
"""
import asyncio
import sys
import io
import os
from flask import Flask, render_template, request, jsonify
from competitor_discovery_agent import discover_competitors
import json

# Set environment variable for UTF-8 encoding
os.environ['PYTHONIOENCODING'] = 'utf-8'

# Reconfigure stdout/stderr to handle Unicode safely
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

app = Flask(__name__)

@app.route('/')
def index():
    """Render the main page"""
    return render_template('index.html')

@app.route('/discover', methods=['POST'])
def discover():
    """Handle competitor discovery request"""
    try:
        data = request.get_json()
        product_url = data.get('url', '').strip()

        if not product_url:
            return jsonify({'error': 'Please provide a product URL'}), 400

        if not product_url.startswith('http'):
            return jsonify({'error': 'Please provide a valid URL starting with http:// or https://'}), 400

        # Run the async competitor discovery
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(discover_competitors(product_url))
        loop.close()

        # Convert Pydantic model to dict
        result_dict = result.model_dump()

        return jsonify({
            'success': True,
            'data': result_dict
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

if __name__ == '__main__':
    print("\n" + "="*80)
    print("COMPETITOR DISCOVERY WEB UI")
    print("="*80)
    print("\nStarting server at: http://localhost:5000")
    print("Press Ctrl+C to stop the server\n")
    app.run(debug=False, host='0.0.0.0', port=5000)
