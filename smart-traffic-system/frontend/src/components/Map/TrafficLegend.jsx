import React from "react";

/**
 * Traffic Legend Component - Google Maps style
 * Shows color coding for traffic congestion levels
 */
const TrafficLegend = ({ show = true }) => {
  if (!show) return null;

  const legendItems = [
    { color: '#0F9D58', label: 'Thông thoáng', description: '>80% tốc độ tối đa' },
    { color: '#F4B400', label: 'Bình thường', description: '50-80% tốc độ tối đa' },
    { color: '#FF6D00', label: 'Đông đúc', description: '30-50% tốc độ tối đa' },
    { color: '#DB4437', label: 'Kẹt cứng', description: '<30% tốc độ tối đa' },
  ];

  return (
    <div
      style={{
        position: 'absolute',
        bottom: '30px',
        right: '10px',
        backgroundColor: 'white',
        padding: '12px 16px',
        borderRadius: '8px',
        boxShadow: '0 2px 6px rgba(0,0,0,0.3)',
        zIndex: 1000,
        minWidth: '160px',
        fontFamily: 'Roboto, Arial, sans-serif',
      }}
    >
      <h4 style={{ 
        margin: '0 0 10px 0', 
        fontSize: '14px',
        fontWeight: '500',
        color: '#202124'
      }}>
        🚦 Mức độ giao thông
      </h4>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
        {legendItems.map((item, index) => (
          <div 
            key={index} 
            style={{ 
              display: 'flex', 
              alignItems: 'center', 
              gap: '8px'
            }}
            title={item.description}
          >
            <div
              style={{
                width: '24px',
                height: '6px',
                backgroundColor: item.color,
                borderRadius: '3px',
              }}
            />
            <span style={{ fontSize: '12px', color: '#5F6368' }}>
              {item.label}
            </span>
          </div>
        ))}
      </div>
      <div style={{
        marginTop: '10px',
        paddingTop: '8px',
        borderTop: '1px solid #DADCE0',
        fontSize: '10px',
        color: '#9AA0A6',
        textAlign: 'center'
      }}>
        🤖 AI Traffic Prediction
      </div>
    </div>
  );
};

export default TrafficLegend;
