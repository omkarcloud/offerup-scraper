"""The GraphQL documents offerup.com's own pages send to POST /api/graphql, word for
word (read from the site's scripts and its page calls on 2026-12-05). The site
has introspection off, so each selection is the one its own page asks for.

OPERATIONS maps an operation name to its document; fetch.graphql() sends one.
"""

# GetModularFeed: the search / category feed: listing tiles, the filters with their options, the next cursor.
FEED = """query GetModularFeed($searchParams: [SearchParam], $debug: Boolean = false) {
  modularFeed(params: $searchParams, debug: $debug) {
    analyticsData {
      requestId
      searchPerformedEventUniqueId
      searchSessionId
      __typename
    }
    categoryInfo {
      categoryId
      isForcedCategory
      __typename
    }
    feedAdditions
    filters {
      ...modularFilterNumericRange
      ...modularFilterSelectionList
      __typename
    }
    legacyFeedOptions {
      ...legacyFeedOptionListSelection
      ...legacyFeedOptionNumericRange
      __typename
    }
    looseTiles {
      ...modularTileBanner
      ...modularTileBingAd
      ...modularTileGoogleDisplayAd
      ...modularTileJob
      ...modularTileEmptyState
      ...modularTileListing
      ...modularTileLocalDisplayAd
      ...modularTileSearchAlert
      ...modularTileSellerAd
      ...modularModuleTileAdsPostXAd
      __typename
    }
    modules {
      ...modularGridModule
      __typename
    }
    pageCursor
    query {
      ...modularQueryInfo
      __typename
    }
    requestTimeMetadata {
      resolverComputationTimeSeconds
      serviceRequestTimeSeconds
      totalResolverTimeSeconds
      __typename
    }
    searchAlert {
      alertId
      alertStatus
      searchAlertCount
      __typename
    }
    personalizationPath
    debugInformation @include(if: $debug) {
      rankedListings {
        listingId
        attributes {
          key
          value
          __typename
        }
        __typename
      }
      lastViewedItems {
        listingId
        attributes {
          key
          value
          __typename
        }
        __typename
      }
      categoryAffinities {
        affinity
        count
        decay
        affinityOwner
        __typename
      }
      rankingStats {
        key
        value
        __typename
      }
      __typename
    }
    __typename
  }
}

fragment modularFilterNumericRange on ModularFeedNumericRangeFilter {
  isExpandedHighlight
  lowerBound {
    ...modularFilterNumericRangeBound
    __typename
  }
  shortcutLabel
  shortcutRank
  subTitle
  targetName
  title
  type
  upperBound {
    ...modularFilterNumericRangeBound
    __typename
  }
  __typename
}

fragment modularFilterNumericRangeBound on ModularFeedNumericRangeFilterNumericRangeBound {
  label
  limit
  placeholderText
  targetName
  value
  __typename
}

fragment modularFilterSelectionList on ModularFeedSelectionListFilter {
  targetName
  title
  subTitle
  shortcutLabel
  shortcutRank
  type
  isExpandedHighlight
  options {
    ...modularFilterSelectionListOption
    __typename
  }
  __typename
}

fragment modularFilterSelectionListOption on ModularFeedSelectionListFilterOption {
  isDefault
  isSelected
  label
  subLabel
  value
  __typename
}

fragment legacyFeedOptionListSelection on FeedOptionListSelection {
  label
  labelShort
  name
  options {
    default
    label
    labelShort
    selected
    subLabel
    value
    __typename
  }
  position
  queryParam
  type
  __typename
}

fragment legacyFeedOptionNumericRange on FeedOptionNumericRange {
  label
  labelShort
  leftQueryParam
  lowerBound
  name
  options {
    currentValue
    label
    textHint
    __typename
  }
  position
  rightQueryParam
  type
  units
  upperBound
  __typename
}

fragment modularTileBanner on ModularFeedTileBanner {
  tileId
  tileType
  title
  __typename
}

fragment modularTileBingAd on ModularFeedTileBingAd {
  tileId
  bingAd {
    ouAdId
    adExperimentId
    adNetwork
    adRequestId
    adTileType
    adSettings {
      repeatClickRefractoryPeriodMillis
      collapsible
      __typename
    }
    bingClientId
    clickFeedbackUrl
    clickReturnUrl
    contentUrl
    deepLinkEnabled
    experimentDataHash
    image {
      height
      url
      width
      __typename
    }
    impressionFeedbackUrl
    impressionUrls
    viewableImpressionUrls
    installmentInfo {
      amount
      description
      downPayment
      __typename
    }
    itemName
    lowPrice
    price
    searchId
    sellerName
    templateFields {
      key
      value
      __typename
    }
    __typename
  }
  tileType
  __typename
}

fragment modularTileGoogleDisplayAd on ModularFeedTileGoogleDisplayAd {
  tileId
  googleDisplayAd {
    ouAdId
    additionalSizes
    adExperimentId
    adHeight
    adNetwork
    adPage
    adRequestId
    adTileType
    adWidth
    adaptive
    channel
    clickFeedbackUrl
    clientId
    contentUrl
    customTargeting {
      key
      values
      __typename
    }
    displayAdType
    errorDrawable {
      actionPath
      listImage {
        height
        url
        urlDark
        width
        __typename
      }
      __typename
    }
    experimentDataHash
    formatIds
    impressionFeedbackUrl
    personalizationProperties {
      key
      values
      __typename
    }
    prebidConfigs {
      key
      values {
        timeout
        tamSlotUUID
        liftoffPlacementIDs
        nimbusPriceMapping
        adPosition
        __typename
      }
      __typename
    }
    renderLocation
    searchId
    searchQuery
    templateId
    __typename
  }
  tileType
  __typename
}

fragment modularTileJob on ModularFeedTileJob {
  tileId
  tileType
  job {
    address {
      city
      state
      zipcode
      __typename
    }
    companyName
    datePosted
    image {
      height
      url
      width
      __typename
    }
    industry
    jobId
    jobListingUrl
    jobOwnerId
    pills {
      text
      type
      __typename
    }
    title
    apply {
      method
      value
      __typename
    }
    wageDisplayValue
    provider
    __typename
  }
  __typename
}

fragment modularTileEmptyState on ModularFeedTileEmptyState {
  tileId
  tileType
  title
  description
  iconType
  __typename
}

fragment modularTileListing on ModularFeedTileListing {
  tileId
  listing {
    ...modularListing
    __typename
  }
  tileType
  __typename
}

fragment modularListing on ModularFeedListing {
  listingId
  conditionText
  flags
  image {
    height
    url
    width
    __typename
  }
  video {
    url
    thumbnailUrl
    width
    height
    __typename
  }
  isFirmPrice
  locationName
  approximateLocation {
    latitude
    longitude
    __typename
  }
  price
  title
  vehicleMiles
  __typename
}

fragment modularTileLocalDisplayAd on ModularFeedTileLocalDisplayAd {
  tileId
  localDisplayAd {
    ouAdId
    adExperimentId
    adNetwork
    adRequestId
    adTileType
    advertiserId
    businessName
    callToAction
    callToActionType
    clickFeedbackUrl
    contentUrl
    experimentDataHash
    headline
    image {
      height
      url
      width
      __typename
    }
    impressionFeedbackUrl
    searchId
    __typename
  }
  tileType
  __typename
}

fragment modularTileSearchAlert on ModularFeedTileSearchAlert {
  tileId
  tileType
  title
  __typename
}

fragment modularTileSellerAd on ModularFeedTileSellerAd {
  tileId
  listing {
    ...modularListing
    __typename
  }
  sellerAd {
    ouAdId
    adId
    adExperimentId
    adNetwork
    adRequestId
    adTileType
    clickFeedbackUrl
    experimentDataHash
    impressionFeedbackUrl
    searchId
    __typename
  }
  tileType
  __typename
}

fragment modularModuleTileAdsPostXAd on ModularFeedTileAdsPostXAd {
  ...modularTileAdsPostXAd
  moduleId
  moduleRank
  moduleType
  __typename
}

fragment modularTileAdsPostXAd on ModularFeedTileAdsPostXAd {
  tileId
  adsPostXAd {
    ouAdId
    adExperimentId
    adNetwork
    adRequestId
    adTileType
    clickFeedbackUrl
    experimentDataHash
    impressionFeedbackUrl
    searchId
    offer {
      beacons {
        noThanksClick
        close
        __typename
      }
      title
      description
      clickUrl
      image
      pixel
      ctaYes
      ctaNo
      perkswallLabel
      perkswallUrl
      __typename
    }
    __typename
  }
  tileType
  __typename
}

fragment modularGridModule on ModularFeedModuleGrid {
  moduleId
  collection
  formFactor
  grid {
    actionPath
    tiles {
      ...modularModuleTileBingAd
      ...modularModuleTileGoogleDisplayAd
      ...modularModuleTileListing
      ...modularModuleTileLocalDisplayAd
      ...modularModuleTileSellerAd
      __typename
    }
    __typename
  }
  moduleType
  rank
  rowIndex
  searchId
  subTitle
  title
  infoActionPath
  feedIndex
  __typename
}

fragment modularModuleTileBingAd on ModularFeedTileBingAd {
  ...modularTileBingAd
  moduleId
  moduleRank
  moduleType
  __typename
}

fragment modularModuleTileGoogleDisplayAd on ModularFeedTileGoogleDisplayAd {
  ...modularTileGoogleDisplayAd
  moduleId
  moduleRank
  moduleType
  __typename
}

fragment modularModuleTileListing on ModularFeedTileListing {
  ...modularTileListing
  moduleId
  moduleRank
  moduleType
  __typename
}

fragment modularModuleTileLocalDisplayAd on ModularFeedTileLocalDisplayAd {
  ...modularTileLocalDisplayAd
  moduleId
  moduleRank
  moduleType
  __typename
}

fragment modularModuleTileSellerAd on ModularFeedTileSellerAd {
  ...modularTileSellerAd
  moduleId
  moduleRank
  moduleType
  __typename
}

fragment modularQueryInfo on ModularFeedQueryInfo {
  appliedQuery
  decisionType
  originalQuery
  suggestedQuery
  __typename
}"""

# GetListingDetailByListingId: one listing by its uuid.
LISTING = """query GetListingDetailByListingId($listingId: ID!, $isLoggedIn: Boolean = false, $deviceLocation: DeviceLocation) {
  listing(listingId: $listingId, deviceLocation: $deviceLocation) {
    ...listingDetail
    __typename
  }
}

fragment listingDetail on Listing {
  id
  availabilityConfirmedAt
  badges
  condition
  description
  descriptionHast
  distance {
    unit
    value
    __typename
  }
  extractedAttributes {
    attributeName
    attributeValue
    attributeValueSource
    __typename
  }
  fulfillmentDetails {
    buyItNowEnabled
    canShipToBuyer
    estimatedDeliveryDateEnd
    estimatedDeliveryDateStart
    localPickupEnabled
    sellerPaysShipping
    shippingEnabled
    shippingParcelId
    shippingPrice
    showAsShipped
    __typename
  }
  externalCheckoutDetails {
    extMerchantCheckoutUrl
    extMerchantMarketplaceType
    extMerchantProductId
    extMerchantStore
    __typename
  }
  isFirmOnPrice
  isIndexable
  isLocal
  isMerchantItem
  lastEdited
  listingCategory {
    id
    categoryAttributeMap {
      attributeName
      attributePriority
      attributeUILabel
      attributeValue
      attributeValueSource
      __typename
    }
    categoryV2 {
      id
      l1Id
      l1Name
      l2Id
      l2Name
      l3Id
      l3Name
      name
      category {
        id
        slug
        label
        ancestors {
          id
          slug
          label
          __typename
        }
        __typename
      }
      __typename
    }
    __typename
  }
  listingId
  locationDetails {
    distance
    latitude
    locationName
    longitude
    __typename
  }
  media {
    ...mediaImage
    ...mediaVideo
    __typename
  }
  merchantId
  merchantProfile {
    avatar {
      small {
        url
        __typename
      }
      __typename
    }
    description
    emailAddress
    legacyUserOwner
    phoneNumber
    publicLocationName
    storeName
    ratingSummary {
      average
      count
      __typename
    }
    __typename
  }
  originalPrice
  originalTitle
  owner {
    id
    profile {
      avatars {
        squareImage
        __typename
      }
      avatarBadges {
        primaryBadge
        secondaryBadge
        __typename
      }
      c2cPhoneNumber {
        countryCode
        nationalNumber
        __typename
      }
      clickToCallEnabled
      dateJoined
      isAutosDealer
      isBusinessAccount
      isPremium
      isSubPrimeDealer
      isTruyouVerified
      name
      notActive
      lastActive
      openingHours {
        day
        hours
        __typename
      }
      phoneNumber
      profileFeatures {
        canClickToCall
        __typename
      }
      publicLocation {
        formattedAddress
        latitude
        longitude
        name
        __typename
      }
      publicLocationName
      itemsPurchased
      itemsSold
      responseTime
      ratingSummary {
        average
        count
        __typename
      }
      reviews {
        attributionIcon
        average
        readMoreUrl
        title
        userReviews {
          profilePhotoUrl
          text
          __typename
        }
        __typename
      }
      websiteLink
      __typename
    }
    __typename
  }
  ownerId
  photos {
    uuid
    detail {
      height
      url
      width
      __typename
    }
    detailFull {
      url
      width
      height
      __typename
    }
    detailSquare {
      height
      url
      width
      __typename
    }
    list {
      height
      url
      width
      __typename
    }
    medium {
      height
      url
      width
      __typename
    }
    squareMedium {
      height
      url
      width
      __typename
    }
    __typename
  }
  postDate
  price
  quantity
  saved @include(if: $isLoggedIn)
  shippingOptions {
    maxHandlingDays
    maxShippingDays
    minHandlingDays
    minShippingDays
    name
    price
    priority
    __typename
  }
  shippingRate {
    maxDeliveryDays
    maxEstimatedDeliveryDate
    minDeliveryDays
    minEstimatedDeliveryDate
    price
    priority
    __typename
  }
  sku
  state
  isRemoved
  title
  vehicleAttributes {
    vehicleBody
    vehicleCityMpg
    vehicleColor
    vehicleDriveTrain
    vehicleDriveTrainClean
    vehicleEngineCylinders
    vehicleEpaCity
    vehicleEpaHighway
    vehicleExternalHistoryReport {
      epochDate
      imageUrl
      issues
      price {
        microUnits
        __typename
      }
      providerName
      reportUrl
      source
      __typename
    }
    vehicleFuelType
    vehicleFundamentals
    vehicleHighwayMpg
    vehicleId
    vehicleMake
    vehicleMiles
    vehicleModel
    vehicleStyleDisplay
    vehicleTitleStatus
    vehicleTransmission
    vehicleTransmissionClean
    vehicleTrim
    vehicleVin
    vehicleYear
    __typename
  }
  __typename
}

fragment mediaImage on MediaImage {
  uuid
  type
  width
  height
  detailImage {
    ...imageFragment
    __typename
  }
  squareImage {
    ...imageFragment
    __typename
  }
  listImage {
    ...imageFragment
    __typename
  }
  __typename
}

fragment mediaVideo on MediaVideo {
  uuid
  type
  width
  height
  video {
    ...videoFragment
    __typename
  }
  thumbnail {
    ...imageFragment
    __typename
  }
  __typename
}

fragment imageFragment on Image {
  uuid
  url
  width
  height
  __typename
}

fragment videoFragment on Video {
  uuid
  url
  width
  height
  durationSeconds
  state
  __typename
}"""

# GetListingDetailByItemId: the same listing by its numeric id.
LISTING_BY_ITEM_ID = """query GetListingDetailByItemId($itemId: Int!, $vehicleHistoryExperiment: String, $isLoggedIn: Boolean = false, $deviceLocation: DeviceLocation) {
  listing(
    itemId: $itemId
    vehicleHistoryExperiment: $vehicleHistoryExperiment
    deviceLocation: $deviceLocation
  ) {
    ...listingDetail
    __typename
  }
}

fragment listingDetail on Listing {
  id
  availabilityConfirmedAt
  badges
  condition
  description
  descriptionHast
  distance {
    unit
    value
    __typename
  }
  extractedAttributes {
    attributeName
    attributeValue
    attributeValueSource
    __typename
  }
  fulfillmentDetails {
    buyItNowEnabled
    canShipToBuyer
    estimatedDeliveryDateEnd
    estimatedDeliveryDateStart
    localPickupEnabled
    sellerPaysShipping
    shippingEnabled
    shippingParcelId
    shippingPrice
    showAsShipped
    __typename
  }
  externalCheckoutDetails {
    extMerchantCheckoutUrl
    extMerchantMarketplaceType
    extMerchantProductId
    extMerchantStore
    __typename
  }
  isFirmOnPrice
  isIndexable
  isLocal
  isMerchantItem
  lastEdited
  listingCategory {
    id
    categoryAttributeMap {
      attributeName
      attributePriority
      attributeUILabel
      attributeValue
      attributeValueSource
      __typename
    }
    categoryV2 {
      id
      l1Id
      l1Name
      l2Id
      l2Name
      l3Id
      l3Name
      name
      category {
        id
        slug
        label
        ancestors {
          id
          slug
          label
          __typename
        }
        __typename
      }
      __typename
    }
    __typename
  }
  listingId
  locationDetails {
    distance
    latitude
    locationName
    longitude
    __typename
  }
  media {
    ...mediaImage
    ...mediaVideo
    __typename
  }
  merchantId
  merchantProfile {
    avatar {
      small {
        url
        __typename
      }
      __typename
    }
    description
    emailAddress
    legacyUserOwner
    phoneNumber
    publicLocationName
    storeName
    ratingSummary {
      average
      count
      __typename
    }
    __typename
  }
  originalPrice
  originalTitle
  owner {
    id
    profile {
      avatars {
        squareImage
        __typename
      }
      avatarBadges {
        primaryBadge
        secondaryBadge
        __typename
      }
      c2cPhoneNumber {
        countryCode
        nationalNumber
        __typename
      }
      clickToCallEnabled
      dateJoined
      isAutosDealer
      isBusinessAccount
      isPremium
      isSubPrimeDealer
      isTruyouVerified
      name
      notActive
      lastActive
      openingHours {
        day
        hours
        __typename
      }
      phoneNumber
      profileFeatures {
        canClickToCall
        __typename
      }
      publicLocation {
        formattedAddress
        latitude
        longitude
        name
        __typename
      }
      publicLocationName
      itemsPurchased
      itemsSold
      responseTime
      ratingSummary {
        average
        count
        __typename
      }
      reviews {
        attributionIcon
        average
        readMoreUrl
        title
        userReviews {
          profilePhotoUrl
          text
          __typename
        }
        __typename
      }
      websiteLink
      __typename
    }
    __typename
  }
  ownerId
  photos {
    uuid
    detail {
      height
      url
      width
      __typename
    }
    detailFull {
      url
      width
      height
      __typename
    }
    detailSquare {
      height
      url
      width
      __typename
    }
    list {
      height
      url
      width
      __typename
    }
    medium {
      height
      url
      width
      __typename
    }
    squareMedium {
      height
      url
      width
      __typename
    }
    __typename
  }
  postDate
  price
  quantity
  saved @include(if: $isLoggedIn)
  shippingOptions {
    maxHandlingDays
    maxShippingDays
    minHandlingDays
    minShippingDays
    name
    price
    priority
    __typename
  }
  shippingRate {
    maxDeliveryDays
    maxEstimatedDeliveryDate
    minDeliveryDays
    minEstimatedDeliveryDate
    price
    priority
    __typename
  }
  sku
  state
  isRemoved
  title
  vehicleAttributes {
    vehicleBody
    vehicleCityMpg
    vehicleColor
    vehicleDriveTrain
    vehicleDriveTrainClean
    vehicleEngineCylinders
    vehicleEpaCity
    vehicleEpaHighway
    vehicleExternalHistoryReport {
      epochDate
      imageUrl
      issues
      price {
        microUnits
        __typename
      }
      providerName
      reportUrl
      source
      __typename
    }
    vehicleFuelType
    vehicleFundamentals
    vehicleHighwayMpg
    vehicleId
    vehicleMake
    vehicleMiles
    vehicleModel
    vehicleStyleDisplay
    vehicleTitleStatus
    vehicleTransmission
    vehicleTransmissionClean
    vehicleTrim
    vehicleVin
    vehicleYear
    __typename
  }
  __typename
}

fragment mediaImage on MediaImage {
  uuid
  type
  width
  height
  detailImage {
    ...imageFragment
    __typename
  }
  squareImage {
    ...imageFragment
    __typename
  }
  listImage {
    ...imageFragment
    __typename
  }
  __typename
}

fragment mediaVideo on MediaVideo {
  uuid
  type
  width
  height
  video {
    ...videoFragment
    __typename
  }
  thumbnail {
    ...imageFragment
    __typename
  }
  __typename
}

fragment imageFragment on Image {
  uuid
  url
  width
  height
  __typename
}

fragment videoFragment on Video {
  uuid
  url
  width
  height
  durationSeconds
  state
  __typename
}"""

# GetSearchFeed: the 'similar items' row of a listing page.
SIMILAR = """query GetSearchFeed($searchParams: [SearchParam]) {
  search(params: $searchParams) {
    ...baseSearchResponse
    forcedCategory {
      id
      __typename
    }
    searchAlert {
      alertId
      __typename
    }
    searchSuggestion {
      itemSource
      originalQuery
      suggestedQuery
      __typename
    }
    query
    requestTimeMetadata {
      resolverComputationTimeSeconds
      serviceRequestTimeSeconds
      totalResolverTimeSeconds
      __typename
    }
    __typename
  }
}

fragment baseSearchResponse on SearchResponse {
  feedItems {
    banner {
      actionBannerType
      label
      __typename
    }
    tile {
      ...tileBingAd
      ...tileGoogleDisplayAd
      ...tileListing
      ...tileLocalDisplayAd
      ...tileSellerAd
      __typename
    }
    type
    __typename
  }
  feedOptions {
    ...feedOptionListSelection
    ...feedOptionNumericRange
    __typename
  }
  feedPresentation {
    columnCount
    showDetailsOnTiles
    __typename
  }
  nextPageCursor
  searchData {
    searchPerformedEventUniqueId
    searchSessionId
    __typename
  }
  __typename
}

fragment tileBingAd on BingAd {
  ...baseBingAd
  clientImpressionFeedbackUrls
  imageHeight
  imageWidth
  numberOfReviews
  priceCurrency
  rating
  searchId
  tileType
  __typename
}

fragment tileGoogleDisplayAd on GoogleDisplayAd {
  ...baseGoogleDisplayAd
  additionalSizes
  adPage
  channel
  searchId
  searchQuery
  templateId
  tileType
  __typename
}

fragment tileListing on Listing {
  id
  category {
    id
    __typename
  }
  condition
  fulfillmentDetails {
    sellerPaysShipping
    shippingEnabled
    shippingPrice
    showShippingIconInFeed
    __typename
  }
  isMerchantItem
  locationDetails {
    distance
    locationName
    __typename
  }
  merchantId
  photos {
    detail {
      height
      url
      width
      __typename
    }
    list {
      height
      url
      width
      __typename
    }
    small {
      height
      url
      width
      __typename
    }
    square {
      height
      url
      width
      __typename
    }
    squareSmall {
      height
      url
      width
      __typename
    }
    uuid
    __typename
  }
  postDate
  price
  showCallForPrice
  state
  title
  vehicleAttributes {
    vehicleMake
    vehicleMiles
    vehicleModel
    vehicleYear
    __typename
  }
  __typename
}

fragment tileLocalDisplayAd on LocalDisplayAd {
  ...baseLocalDisplayAd
  searchId
  tileType
  __typename
}

fragment tileSellerAd on SellerAd {
  ouAdId
  adExperimentId
  adMediationId
  adNetwork
  adRequestId
  campaignId
  clickFeedbackUrl
  impressionFeedbackUrl
  impressionFeedbackUrls
  itemId
  listing {
    ...tileListing
    __typename
  }
  searchId
  tileType
  type
  __typename
}

fragment feedOptionListSelection on FeedOptionListSelection {
  label
  labelShort
  name
  options {
    default
    label
    labelShort
    selected
    subLabel
    value
    __typename
  }
  position
  queryParam
  type
  __typename
}

fragment feedOptionNumericRange on FeedOptionNumericRange {
  label
  labelShort
  leftQueryParam
  lowerBound
  name
  options {
    currentValue
    label
    textHint
    __typename
  }
  position
  rightQueryParam
  type
  units
  upperBound
  __typename
}

fragment baseBingAd on BingAd {
  ouAdId
  adExperimentId
  adMediationId
  adNetwork
  adRequestId
  adSettings {
    repeatClickRefractoryPeriodMillis
    collapsible
    __typename
  }
  bingClientId
  clickFeedbackUrl
  clickReturnUrl
  contentUrl
  deepLinkEnabled
  experimentDataHash
  imageUrl
  impressionFeedbackUrl
  impressionUrls
  viewableImpressionUrls
  installmentInfo {
    amount
    description
    downPayment
    __typename
  }
  itemName
  lowPrice
  price
  sellerName
  templateFields {
    key
    value
    __typename
  }
  type
  __typename
}

fragment baseGoogleDisplayAd on GoogleDisplayAd {
  ouAdId
  adExperimentId
  adHeight
  adMediationId
  adNetwork
  adRequestId
  adWidth
  adaptive
  clickFeedbackUrl
  clientId
  contentUrl
  customTargeting {
    key
    values
    __typename
  }
  displayAdType
  formatIds
  errorDrawable {
    actionPath
    listImage {
      height
      url
      urlDark
      width
      __typename
    }
    __typename
  }
  experimentDataHash
  impressionFeedbackUrl
  personalizationProperties {
    key
    values
    __typename
  }
  prebidConfigs {
    key
    values {
      timeout
      tamSlotUUID
      liftoffPlacementIDs
      nimbusPriceMapping
      adPosition
      __typename
    }
    __typename
  }
  adSettings {
    repeatClickRefractoryPeriodMillis
    timeout
    collapsible
    __typename
  }
  type
  __typename
}

fragment baseLocalDisplayAd on LocalDisplayAd {
  ouAdId
  adExperimentId
  adMediationId
  adNetwork
  adRequestId
  advertiserId
  businessName
  callToAction
  callToActionType
  clickFeedbackUrl
  contentUrl
  experimentDataHash
  headline
  imageUrl
  impressionFeedbackUrl
  locationText
  type
  __typename
}"""

# PublicProfile: a seller's public profile.
SELLER = """query PublicProfile($userId: Int, $vanityUserId: ID) {
  publicProfile(userId: $userId, vanityUserId: $vanityUserId) {
    userId
    avatars {
      xlImage
      squareImage
      xl_image
      square_image
      __typename
    }
    isTruyouVerified
    name
    dateJoined
    publicLocationName
    responseTime
    ratingSummary {
      count
      average
      __typename
    }
    itemsSold
    itemsPurchased
    followers
    ratingAttributes {
      count
      value
      __typename
    }
    badges {
      label
      icon
      __typename
    }
    bio
    featureAttributes {
      clickToCallEnabled
      __typename
    }
    c2cPhoneNumber {
      countryCode
      nationalNumber
      __typename
    }
    isAutosDealer
    isBusinessAccount
    businessAccountId
    isPremium
    isSubPrimeDealer
    isTruyouVerified
    websiteLink
    avatarBadges {
      primaryBadge
      secondaryBadge
      __typename
    }
    publicLocation {
      formattedAddress
      name
      latitude
      longitude
      __typename
    }
    openingHours {
      day
      hours
      __typename
    }
    reviews {
      average
      attributionIcon
      googleReviewsReadMoreUrl
      readMoreUrl
      title
      userReviews {
        text
        profilePhotoUrl
        __typename
      }
      __typename
    }
    notActive
    followers
    following
    isFollowedByMe
    lastActive
    chatFeatures {
      canUseP2P
      __typename
    }
    profileFeatures {
      canClickToCall
      canViewBusinessInfoInProfilePage
      canViewItemsFromThisSeller
      canViewProfileBio
      canViewStoreInventory
      canViewExternalReviews
      __typename
    }
    businessInfo {
      externalReviews {
        average
        googleReviewsReadMoreUrl
        __typename
      }
      valueAddedServices {
        label
        description
        iconUrlLight
        iconUrlDark
        __typename
      }
      truYouVerification {
        isVerified
        verificationDeadline
        verificationDaysRemaining
        verifiedAt
        __typename
      }
      __typename
    }
    __typename
  }
}"""

# GetProfileUserItems: the listings on a seller's profile.
SELLER_LISTINGS = """query GetProfileUserItems($userId: String!, $pageCursor: String, $limit: Int) {
  userListings(userId: $userId, pageCursor: $pageCursor, limit: $limit) {
    pageCursor
    listings {
      id
      listingId
      title
      price
      state
      locationDetails {
        locationName
        __typename
      }
      photos {
        uuid
        list {
          url
          width
          height
          __typename
        }
        detail {
          url
          width
          height
          __typename
        }
        __typename
      }
      vehicleAttributes {
        vehicleMiles
        __typename
      }
      owner {
        profile {
          isSubPrimeDealer
          isAutosDealer
          isBusinessAccount
          __typename
        }
        __typename
      }
      __typename
    }
    __typename
  }
}"""

# GetSearchSuggestions: the search box completions.
SUGGESTIONS = """query GetSearchSuggestions($prefix: String!, $deliveryParam: String, $vertical: String) {
  suggestions(prefix: $prefix, deliveryParam: $deliveryParam, vertical: $vertical) {
    prefix
    suggestions {
      type
      label
      actionPath
      subLabel
      preposition
      __typename
    }
    __typename
  }
}"""

# GetCategories: the category tree.
CATEGORIES = """query GetCategories($input: GetTaxonomyInput, $excludeL3: Boolean = false) {
  getTaxonomy(input: $input) {
    children {
      id
      currentLevelId
      level
      label
      order
      path
      slug
      children {
        id
        currentLevelId
        level
        label
        order
        path
        slug
        children @skip(if: $excludeL3) {
          id
          currentLevelId
          level
          label
          order
          path
          slug
          __typename
        }
        __typename
      }
      __typename
    }
    __typename
  }
}"""

# GeocodeLocation: a ZIP code, a point or a place id -> city, state, ZIP, coordinates.
GEOCODE = """query GeocodeLocation($input: GeocodeLocationInput!) {
  geocodeLocation(input: $input) {
    location {
      city
      latitude
      longitude
      state
      zipCode
      __typename
    }
    __typename
  }
}"""

# AutocompleteLocation: the location picker's completions.
PLACES = """query AutocompleteLocation($input: AutocompleteLocationInput!) {
  autocompleteLocation(input: $input) {
    suggestions {
      title
      subtitle
      placeId
      __typename
    }
    __typename
  }
}"""

OPERATIONS = {
    "GetModularFeed": FEED,
    "GetListingDetailByListingId": LISTING,
    "GetListingDetailByItemId": LISTING_BY_ITEM_ID,
    "GetSearchFeed": SIMILAR,
    "PublicProfile": SELLER,
    "GetProfileUserItems": SELLER_LISTINGS,
    "GetSearchSuggestions": SUGGESTIONS,
    "GetCategories": CATEGORIES,
    "GeocodeLocation": GEOCODE,
    "AutocompleteLocation": PLACES,
}
