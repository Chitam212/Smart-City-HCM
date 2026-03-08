import React from 'react';

/**
 * ErrorBoundary - React Error Boundary Component
 * Task G: Catches JavaScript errors anywhere in child component tree
 * 
 * Features:
 * - Catches render errors, lifecycle errors, constructor errors
 * - Shows friendly fallback UI instead of white screen
 * - Logs error details to console with component stack
 * - Provides retry/refresh capability
 */
class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { 
      hasError: false, 
      error: null,
      errorInfo: null 
    };
  }

  static getDerivedStateFromError(error) {
    // Update state so next render shows fallback UI
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    // Log error to console with component stack
    console.error('🔴 ErrorBoundary caught an error:');
    console.error('Error:', error);
    console.error('Component Stack:', errorInfo.componentStack);
    
    // Store error info for display
    this.setState({ errorInfo });
    
    // In production, you could send to error reporting service
    // e.g., Sentry, LogRocket, etc.
  }

  handleRetry = () => {
    // Reset error state to try rendering again
    this.setState({ hasError: false, error: null, errorInfo: null });
  };

  handleRefresh = () => {
    // Full page refresh
    window.location.reload();
  };

  render() {
    if (this.state.hasError) {
      // Custom fallback UI from props, or default
      if (this.props.fallback) {
        return this.props.fallback;
      }

      // Default fallback UI
      return (
        <div style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          height: '100%',
          minHeight: '200px',
          padding: '40px',
          backgroundColor: '#fff5f5',
          borderRadius: '8px',
          border: '1px solid #feb2b2',
          margin: '20px'
        }}>
          <div style={{ fontSize: '48px', marginBottom: '20px' }}>😵</div>
          <h2 style={{ 
            color: '#c53030', 
            marginBottom: '10px',
            fontSize: '24px',
            fontWeight: 'bold'
          }}>
            Đã xảy ra lỗi!
          </h2>
          <p style={{ 
            color: '#742a2a', 
            marginBottom: '20px',
            textAlign: 'center',
            maxWidth: '400px'
          }}>
            Có lỗi xảy ra trong ứng dụng. Vui lòng thử lại hoặc làm mới trang.
          </p>
          
          {/* Error details (development only) */}
          {process.env.NODE_ENV === 'development' && this.state.error && (
            <details style={{
              marginBottom: '20px',
              padding: '10px',
              backgroundColor: '#1a202c',
              color: '#e2e8f0',
              borderRadius: '4px',
              maxWidth: '100%',
              overflow: 'auto',
              fontSize: '12px',
              fontFamily: 'monospace'
            }}>
              <summary style={{ cursor: 'pointer', marginBottom: '10px' }}>
                Chi tiết lỗi (Dev Mode)
              </summary>
              <pre style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
                {this.state.error.toString()}
                {this.state.errorInfo && this.state.errorInfo.componentStack}
              </pre>
            </details>
          )}
          
          {/* Action buttons */}
          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              onClick={this.handleRetry}
              style={{
                padding: '10px 20px',
                backgroundColor: '#3182ce',
                color: 'white',
                border: 'none',
                borderRadius: '5px',
                cursor: 'pointer',
                fontWeight: 'bold'
              }}
            >
              🔄 Thử lại
            </button>
            <button
              onClick={this.handleRefresh}
              style={{
                padding: '10px 20px',
                backgroundColor: '#718096',
                color: 'white',
                border: 'none',
                borderRadius: '5px',
                cursor: 'pointer',
                fontWeight: 'bold'
              }}
            >
              🔃 Làm mới trang
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

/**
 * MapErrorBoundary - Specialized error boundary for Map component
 */
export class MapErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true };
  }

  componentDidCatch(error, errorInfo) {
    console.error('🗺️ Map component error:', error);
    console.error('Component Stack:', errorInfo.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          height: '100%',
          backgroundColor: '#f0f4f8',
          borderRadius: '8px'
        }}>
          <div style={{ fontSize: '48px', marginBottom: '10px' }}>🗺️</div>
          <p style={{ color: '#4a5568', marginBottom: '15px' }}>
            Không thể tải bản đồ
          </p>
          <button
            onClick={() => window.location.reload()}
            style={{
              padding: '8px 16px',
              backgroundColor: '#4299e1',
              color: 'white',
              border: 'none',
              borderRadius: '4px',
              cursor: 'pointer'
            }}
          >
            Làm mới
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
