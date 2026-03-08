"""Baseline migration - existing schema

Revision ID: 001_baseline
Revises: 
Create Date: 2026-01-15 00:00:00.000000

This baseline migration represents the existing database schema.
It's designed to be run on a new database to set up all tables.

Tables:
- RoadSegment: Road segment information for routing
- TrafficFlowObserved: Traffic flow observations
- RoadAccident: Road accident records
- CityWork: City work/construction records
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '001_baseline'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    Create baseline tables matching existing schema.
    This migration is idempotent - safe to run on existing DB.
    """
    
    # Create RoadSegment table
    op.create_table(
        'RoadSegment',
        sa.Column('id', sa.String(255), primary_key=True),
        sa.Column('roadId', sa.String(255), index=True),
        sa.Column('roadName', sa.String(255), index=True),
        sa.Column('agency_name', sa.String(255)),
        sa.Column('roadClass', sa.String(100), index=True),
        sa.Column('category', sa.Text),
        sa.Column('location', sa.Text),
        sa.Column('startPoint', sa.Text),
        sa.Column('endPoint', sa.Text),
        sa.Column('startKilometer', sa.DECIMAL(10, 3)),
        sa.Column('endKilometer', sa.DECIMAL(10, 3)),
        sa.Column('length', sa.DECIMAL(15, 2)),
        sa.Column('width', sa.DECIMAL(10, 2)),
        sa.Column('carriagewayLength', sa.DECIMAL(15, 2)),
        sa.Column('carriagewayWidth', sa.DECIMAL(10, 2)),
        sa.Column('rightOfWayWidth', sa.DECIMAL(10, 2)),
        sa.Column('totalLaneNumber', sa.Integer),
        sa.Column('laneInfo', sa.Text),
        sa.Column('laneUsage', sa.Text),
        sa.Column('maximumAllowedSpeed', sa.DECIMAL(10, 2)),
        sa.Column('minimumAllowedSpeed', sa.DECIMAL(10, 2)),
        sa.Column('maximumAllowedHeight', sa.DECIMAL(10, 2)),
        sa.Column('maximumAllowedWeight', sa.DECIMAL(10, 2)),
        sa.Column('maximumAllowedWidth', sa.DECIMAL(10, 2)),
        sa.Column('allowedVehicleType', sa.Text),
        sa.Column('roadMaterial', sa.String(100)),
        sa.Column('roadDirection', sa.String(50)),
        sa.Column('medianLength', sa.DECIMAL(15, 2)),
        sa.Column('medianWidth', sa.DECIMAL(10, 2)),
        sa.Column('medianHeight', sa.DECIMAL(10, 2)),
        sa.Column('cyclePathPlacement', sa.String(50)),
        sa.Column('cyclePathLeftWidth', sa.DECIMAL(10, 2)),
        sa.Column('cyclePathLeftHeight', sa.DECIMAL(10, 2)),
        sa.Column('cyclePathRightWidth', sa.DECIMAL(10, 2)),
        sa.Column('cyclePathRightHeight', sa.DECIMAL(10, 2)),
        sa.Column('totalCyclePathWidth', sa.DECIMAL(10, 2)),
        sa.Column('cyclePathMaterial', sa.String(100)),
        sa.Column('pedestrianPathPlacement', sa.String(50)),
        sa.Column('pedestrianPathLeftWidth', sa.DECIMAL(10, 2)),
        sa.Column('pedestrianPathLeftHeight', sa.DECIMAL(10, 2)),
        sa.Column('pedestrianPathRightWidth', sa.DECIMAL(10, 2)),
        sa.Column('pedestrianPathRightHeight', sa.DECIMAL(10, 2)),
        sa.Column('totalPedestrianPathWidth', sa.DECIMAL(10, 2)),
        sa.Column('totalPedestrianPathLength', sa.DECIMAL(15, 2)),
        sa.Column('pedestrianPathMaterial', sa.String(100)),
        sa.Column('bridgeCount', sa.Integer),
        sa.Column('culvertCount', sa.Integer),
        sa.Column('status', sa.String(50), index=True),
        sa.Column('statusDescription', sa.Text),
        sa.Column('roadWork', sa.String(100)),
        sa.Column('municipalityInfo', sa.Text),
        sa.Column('dateCreated', sa.DateTime, server_default=sa.func.now()),
        sa.Column('dateModified', sa.DateTime, onupdate=sa.func.now()),
        if_not_exists=True
    )
    
    # Create TrafficFlowObserved table
    op.create_table(
        'TrafficFlowObserved',
        sa.Column('id', sa.String(255), primary_key=True),
        sa.Column('refRoadSegment', sa.String(255), index=True),
        sa.Column('dateObserved', sa.DateTime, index=True),
        sa.Column('dateObservedFrom', sa.DateTime),
        sa.Column('dateObservedTo', sa.DateTime),
        sa.Column('intensity', sa.Integer),
        sa.Column('occupancy', sa.Float),
        sa.Column('averageVehicleSpeed', sa.Float),
        sa.Column('averageVehicleLength', sa.Float),
        sa.Column('averageHeadwayTime', sa.Float),
        sa.Column('averageGapDistance', sa.Float),
        sa.Column('congested', sa.Boolean),
        sa.Column('laneId', sa.Integer),
        sa.Column('laneDirection', sa.String(50)),
        sa.Column('reversedLane', sa.Boolean),
        sa.Column('vehicleType', sa.String(100)),
        sa.Column('vehicleSubType', sa.String(100)),
        sa.Column('location', sa.Text),
        sa.Column('address', sa.Text),
        sa.Column('areaServed', sa.String(255)),
        sa.Column('source', sa.String(255)),
        sa.Column('dataProvider', sa.String(255)),
        sa.Column('name', sa.String(255)),
        sa.Column('description', sa.Text),
        sa.Column('dateCreated', sa.DateTime, server_default=sa.func.now()),
        sa.Column('dateModified', sa.DateTime, onupdate=sa.func.now()),
        if_not_exists=True
    )
    
    # Create RoadAccident table
    op.create_table(
        'RoadAccident',
        sa.Column('id', sa.String(255), primary_key=True),
        sa.Column('localId', sa.String(255)),
        sa.Column('accidentDate', sa.DateTime, index=True),
        sa.Column('location', sa.Text),
        sa.Column('address', sa.Text),
        sa.Column('roadId', sa.String(255), index=True),
        sa.Column('roadSegment', sa.String(255)),
        sa.Column('accidentType', sa.String(100)),
        sa.Column('accidentDescription', sa.Text),
        sa.Column('status', sa.String(50), index=True),
        sa.Column('accidentStatisticalDate', sa.DateTime),
        sa.Column('numPassengersDead', sa.Integer),
        sa.Column('numPassengersInjured', sa.Integer),
        sa.Column('numPedestriansDead', sa.Integer),
        sa.Column('numPedestriansInjured', sa.Integer),
        sa.Column('totalInjured', sa.Integer),
        sa.Column('totalDeadPeopleWithin24Hours', sa.Integer),
        sa.Column('totalDeadPeopleWithin30Days', sa.Integer),
        sa.Column('weatherConditions', sa.String(100)),
        sa.Column('roadSurface', sa.String(100)),
        sa.Column('pedestrianInvolved', sa.Boolean),
        sa.Column('weakestVehicle', sa.String(100)),
        sa.Column('vehiclesInvolved', sa.Text),
        sa.Column('source', sa.String(255)),
        sa.Column('dataProvider', sa.String(255)),
        sa.Column('name', sa.String(255)),
        sa.Column('description', sa.Text),
        sa.Column('dateCreated', sa.DateTime, server_default=sa.func.now()),
        sa.Column('dateModified', sa.DateTime, onupdate=sa.func.now()),
        if_not_exists=True
    )
    
    # Create CityWork table
    op.create_table(
        'CityWork',
        sa.Column('id', sa.String(255), primary_key=True),
        sa.Column('refRoadSegment', sa.String(255), index=True),
        sa.Column('workType', sa.String(100)),
        sa.Column('workState', sa.String(50), index=True),
        sa.Column('territorialArea', sa.String(255)),
        sa.Column('workNumber', sa.String(100)),
        sa.Column('startDate', sa.DateTime),
        sa.Column('endDate', sa.DateTime),
        sa.Column('allowedVehicle', sa.Text),
        sa.Column('busImpacted', sa.Text),
        sa.Column('contractingAuthority', sa.String(255)),
        sa.Column('countOfBusLineImpacted', sa.Integer),
        sa.Column('countOfDerogation', sa.Integer),
        sa.Column('countOfRailwayLineImpacted', sa.Integer),
        sa.Column('countOfSchoolBusLineImpacted', sa.Integer),
        sa.Column('countOfSchoolLineImpacted', sa.Integer),
        sa.Column('decrees', sa.Text),
        sa.Column('derogation', sa.Text),
        sa.Column('evlesAverted', sa.Text),
        sa.Column('infrastructureFunction', sa.Text),
        sa.Column('location', sa.Text),
        sa.Column('mainContractingCompany', sa.String(255)),
        sa.Column('maxAuthorizedTonnage', sa.Float),
        sa.Column('openingHour', sa.Text),
        sa.Column('railwayImpacted', sa.Text),
        sa.Column('schoolBusImpacted', sa.Text),
        sa.Column('schoolImpacted', sa.Text),
        sa.Column('source', sa.String(255)),
        sa.Column('dataProvider', sa.String(255)),
        sa.Column('name', sa.String(255)),
        sa.Column('description', sa.Text),
        sa.Column('dateCreated', sa.DateTime, server_default=sa.func.now()),
        sa.Column('dateModified', sa.DateTime, onupdate=sa.func.now()),
        if_not_exists=True
    )


def downgrade() -> None:
    """
    Drop all tables (reverse migration).
    WARNING: This will delete all data!
    """
    op.drop_table('CityWork')
    op.drop_table('RoadAccident')
    op.drop_table('TrafficFlowObserved')
    op.drop_table('RoadSegment')
